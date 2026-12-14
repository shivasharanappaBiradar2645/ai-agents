from collections import defaultdict
import sys
import os
import json
import re
import uuid
from typing import Literal, Optional
from dotenv import load_dotenv
import openai
from pydantic import BaseModel, Field
import kuzu
import networkx as nx
from pyvis.network import Network

load_dotenv()

def get_client():
    api_key = os.environ.get("GROQKEYy") 
    base_url = os.environ.get("OPENAI_BASE_URL", "https://api.groq.com/openai/v1")
    return openai.OpenAI(api_key=api_key, base_url=base_url)

MODEL = os.environ.get("MODEL", "openai/gpt-oss-120b")
DB_PATH = os.environ.get("KUZU_DB_PATH", "loom_kuzu.db")



class Node(BaseModel):
    name: str
    aliases: list[str] = Field(default_factory=list)
    type: Literal["Person", "Place", "Event", "Concept", "Organization", "Object"]
    description: str


class Edge(BaseModel):
    source: str
    target: str
    relation: str
    evidence: str


class Extraction(BaseModel):
    nodes: list[Node]
    edges: list[Edge]


class ConflictItem(BaseModel):
    entity: str
    prior_chapter: int
    prior_fact: str
    new_fact: str
    explanation: str
    severity: Literal["high", "medium", "low"]


class ConflictAnalysis(BaseModel):
    has_conflicts: bool
    summary: str
    conflicts: list[ConflictItem] = Field(default_factory=list)



def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def evidence_ok(evidence: str, text: str) -> bool:
    src = norm(text)
    parts = [norm(p) for p in evidence.split("...") if norm(p)]
    if not parts:
        return False
    return all(p in src for p in parts)


def clean_extraction(data: Extraction, text: str, existing_entities: Optional[dict[str, dict]] = None) -> Extraction:
    lookup = {}

    if existing_entities:
        owners = defaultdict(set)
        for canon, meta in existing_entities.items():
            lookup[canon.lower()] = canon
            for a in meta.get("aliases", []):
                lookup[a.lower()] = canon
            for p in canon.lower().split():
                owners[p].add(canon)
        # Only map a name part when exactly one entity owns it (prevents "Verma" or "Velaghat" false merges)
        for p, who in owners.items():
            if len(who) == 1:
                lookup.setdefault(p, next(iter(who)))

    for n in data.nodes:
        lookup.setdefault(n.name.lower(), n.name)
        for a in n.aliases:
            lookup.setdefault(a.lower(), n.name)

    canonical_nodes: dict[str, Node] = {}
    for n in data.nodes:
        canon_name = lookup.get(n.name.lower(), n.name)
        inherited_type = n.type
        if existing_entities and canon_name in existing_entities:
            inherited_type = existing_entities[canon_name].get("type", n.type)

        extra_aliases = [n.name] if n.name.lower() != canon_name.lower() else []
        combined_aliases = list(dict.fromkeys(n.aliases + extra_aliases))

        if canon_name not in canonical_nodes:
            canonical_nodes[canon_name] = Node(
                name=canon_name,
                aliases=combined_aliases,
                type=inherited_type,
                description=n.description,
            )
        else:
            existing = canonical_nodes[canon_name]
            existing.aliases = list(dict.fromkeys(existing.aliases + combined_aliases))
            if len(n.description) > len(existing.description):
                existing.description = n.description

    good_edges = []
    for e in data.edges:
        s = lookup.get(e.source.lower(), e.source)
        t = lookup.get(e.target.lower(), e.target)

        if existing_entities and s in existing_entities and s not in canonical_nodes:
            prev = existing_entities[s]
            canonical_nodes[s] = Node(
                name=s,
                aliases=prev["aliases"],
                type=prev["type"],
                description=prev["description"],
            )
        if existing_entities and t in existing_entities and t not in canonical_nodes:
            prev = existing_entities[t]
            canonical_nodes[t] = Node(
                name=t,
                aliases=prev["aliases"],
                type=prev["type"],
                description=prev["description"],
            )

        if s not in canonical_nodes and (not existing_entities or s not in existing_entities):
            print(f"[warn] dropped edge (unknown source): {e.source} -[{e.relation}]-> {e.target}")
            continue
        if t not in canonical_nodes and (not existing_entities or t not in existing_entities):
            print(f"[warn] dropped edge (unknown target): {e.source} -[{e.relation}]-> {e.target}")
            continue
        if not evidence_ok(e.evidence, text):
            print(f"[warn] dropped edge (evidence not verbatim): {s} -[{e.relation}]-> {t}")
            continue
        good_edges.append(e.model_copy(update={"source": s, "target": t}))

    return Extraction(nodes=list(canonical_nodes.values()), edges=good_edges)


def extract_chapter(chapter_text: str, chapter_no: int, existing_entities: Optional[dict[str, dict]] = None) -> Extraction:
    print(f"\n[1/4] Extracting entities and relationships for Chapter {chapter_no}...")
    client = get_client()

    known_instructions = ""
    if existing_entities:
        known_lines = [
            f"- {name} ({meta['type']}) [aliases: {', '.join(meta['aliases']) if meta['aliases'] else 'none'}]"
            for name, meta in existing_entities.items()
        ]
        known_instructions = (
            "\n\nKNOWN ENTITIES FROM PREVIOUS CHAPTERS:\n"
            + "\n".join(known_lines)
            + "\n\nCRITICAL RESOLUTION RULE:\n"
            "- If an entity in this chapter refers to one of the known entities above (even if called by a first name, title, or short name like 'Alice' for 'Alice Smith', 'Dr. Smith' for 'Dr. Jane Smith', or 'Acme' for 'Acme Corporation'), YOU MUST USE THE EXACT CANONICAL NAME above as the node name, and record the short name under 'aliases'."
        )

    resp = client.chat.completions.parse(
        model=MODEL,
        max_completion_tokens=8000,
        reasoning_effort="low",
        messages=[{
            "role": "user",
            "content": (
                f"Chapter {chapter_no}. Build a knowledge graph from this text.\n"
                "Rules:\n"
                "- Create a node for every person, place, organization, event, AND important concept.\n"
                "- Skip trivial props.\n"
                "- Every edge endpoint MUST be listed in nodes. If an edge needs an entity, add it as a node first.\n"
                "- Record family and social relations when stated (parent_of, sibling_of, colleague_of, etc).\n"
                "- Only record what the text explicitly states. No interpretation or inference.\n"
                "- relation: short lowercase snake_case, reuse the same name for the same meaning.\n"
                "- evidence: one short contiguous quote copied exactly from the text.\n"
                "- aliases: other names or nicknames used for the entity in this chapter."
                + known_instructions
                + "\n\nTEXT:\n"
                + chapter_text
            ),
        }],
        response_format=Extraction,
    )
    msg = resp.choices[0].message
    if msg.parsed is None:
        raise RuntimeError(f"Parse failed. finish_reason={resp.choices[0].finish_reason}, refusal={msg.refusal}")
    return clean_extraction(msg.parsed, chapter_text, existing_entities=existing_entities)



class KuzuGraph:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self.db = kuzu.Database(db_path)
        self.conn = kuzu.Connection(self.db)
        self._init_schema()

    def _init_schema(self):
        self.conn.execute("""
            CREATE NODE TABLE IF NOT EXISTS Entity(
                name STRING,
                type STRING,
                description STRING,
                aliases STRING[],
                first_seen INT64,
                last_seen INT64,
                PRIMARY KEY(name)
            )
        """)
        self.conn.execute("""
            CREATE NODE TABLE IF NOT EXISTS Chapter(
                id INT64,
                title STRING,
                source_file STRING,
                PRIMARY KEY(id)
            )
        """)
        self.conn.execute("""
            CREATE REL TABLE IF NOT EXISTS RelatedTo(
                FROM Entity TO Entity,
                relation STRING,
                evidence STRING,
                chapter INT64,
                MANY_MANY
            )
        """)
        self.conn.execute("""
            CREATE NODE TABLE IF NOT EXISTS ConflictRecord(
                id STRING,
                chapter INT64,
                entity STRING,
                prior_chapter INT64,
                prior_fact STRING,
                new_fact STRING,
                explanation STRING,
                severity STRING,
                PRIMARY KEY(id)
            )
        """)
        self.conn.execute("""
            CREATE NODE TABLE IF NOT EXISTS Note(
                id STRING,
                chapter INT64,
                text STRING,
                PRIMARY KEY(id)
            )
        """)
        self.conn.execute("""
            CREATE REL TABLE IF NOT EXISTS HAS_NOTE(
                FROM Entity TO Note,
                MANY_MANY
            )
        """)

    def add_note(self, name: str, chapter: int, text: str):
        nid = str(uuid.uuid4())[:8]
        self.conn.execute(
            "CREATE (:Note {id: $id, chapter: $c, text: $t})",
            {"id": nid, "c": chapter, "t": text}
        )
        self.conn.execute(
            "MATCH (e:Entity {name: $n}), (x:Note {id: $id}) CREATE (e)-[:HAS_NOTE]->(x)",
            {"n": name, "id": nid}
        )

    def get_notes(self, names: list[str], before_chapter: int) -> list[tuple]:
        if not names:
            return []
        res = self.conn.execute(
            "MATCH (e:Entity)-[:HAS_NOTE]->(n:Note) "
            "WHERE e.name IN $names AND n.chapter < $c "
            "RETURN e.name, n.chapter, n.text ORDER BY n.chapter",
            {"names": names, "c": before_chapter}
        )
        out = []
        while res.has_next():
            out.append(res.get_next())
        return out

    def wipe_chapter(self, ch: int):
        p = {"c": ch}
        self.conn.execute("MATCH ()-[r:RelatedTo]->() WHERE r.chapter=$c DELETE r", p)
        self.conn.execute("MATCH (c:ConflictRecord) WHERE c.chapter=$c DELETE c", p)
        self.conn.execute("MATCH (n:Note) WHERE n.chapter=$c DETACH DELETE n", p)
        self.conn.execute("MATCH (c:Chapter) WHERE c.id=$c DELETE c", p)

    def get_existing_entities(self) -> dict[str, dict]:
        """Returns map of entity names (canonical) to their metadata and aliases."""
        entities = {}
        res = self.conn.execute("MATCH (e:Entity) RETURN e.name, e.type, e.description, e.aliases, e.first_seen, e.last_seen")
        while res.has_next():
            row = res.get_next()
            entities[row[0]] = {
                "name": row[0],
                "type": row[1],
                "description": row[2],
                "aliases": row[3] or [],
                "first_seen": row[4],
                "last_seen": row[5],
            }
        return entities

    def get_existing_chapters(self) -> list[int]:
        res = self.conn.execute("MATCH (c:Chapter) RETURN c.id ORDER BY c.id")
        chapters = []
        while res.has_next():
            chapters.append(res.get_next()[0])
        return chapters

    def get_subgraph_for_entities(self, entity_names: list[str], before_chapter: int) -> list[dict]:
        """Retrieves existing relationships involving given entities prior to given chapter."""
        if not entity_names:
            return []
        query = """
            MATCH (a:Entity)-[r:RelatedTo]->(b:Entity)
            WHERE (a.name IN $names OR b.name IN $names) AND r.chapter < $ch
            RETURN a.name, a.type, a.description, r.relation, b.name, b.type, b.description, r.evidence, r.chapter
        """
        res = self.conn.execute(query, {"names": entity_names, "ch": before_chapter})
        facts = []
        while res.has_next():
            row = res.get_next()
            facts.append({
                "source": row[0],
                "source_type": row[1],
                "source_desc": row[2],
                "relation": row[3],
                "target": row[4],
                "target_type": row[5],
                "target_desc": row[6],
                "evidence": row[7],
                "chapter": row[8],
            })
        return facts

    def check_conflicts(self, new_extraction: Extraction, chapter_no: int) -> ConflictAnalysis:
        existing_entities = self.get_existing_entities()
        if not existing_entities:
            return ConflictAnalysis(
                has_conflicts=False,
                summary=f"First chapter in database (Chapter {chapter_no}). No prior facts to conflict with.",
                conflicts=[],
            )

        canonical_lookup = {}
        for canon, data in existing_entities.items():
            canonical_lookup[canon.lower()] = canon
            for alias in data["aliases"]:
                canonical_lookup[alias.lower()] = canon

        matched_entity_names = set()
        structural_conflicts = []

        for node in new_extraction.nodes:
            canon = canonical_lookup.get(node.name.lower())
            if not canon:
                for a in node.aliases:
                    if a.lower() in canonical_lookup:
                        canon = canonical_lookup[a.lower()]
                        break
            if canon:
                matched_entity_names.add(canon)
                prev_data = existing_entities[canon]
                if prev_data["type"] != node.type:
                    structural_conflicts.append(ConflictItem(
                        entity=canon,
                        prior_chapter=prev_data["first_seen"],
                        prior_fact=f"Entity '{canon}' was defined as type '{prev_data['type']}'",
                        new_fact=f"Entity '{canon}' is now defined as type '{node.type}'",
                        explanation=f"Entity category changed from {prev_data['type']} to {node.type}.",
                        severity="high",
                    ))

        notes = self.get_notes(list(matched_entity_names), chapter_no)
        notes_summary = [f"- [Ch {c}] {n}: {t}" for n, c, t in notes]
        prior_facts = self.get_subgraph_for_entities(list(matched_entity_names), before_chapter=chapter_no)

        if not prior_facts and not notes and not structural_conflicts:
            return ConflictAnalysis(
                has_conflicts=False,
                summary="No overlapping facts or notes from previous chapters.",
                conflicts=[],
            )

        prior_facts_summary = []
        for pf in prior_facts:
            prior_facts_summary.append(
                f"- [Chapter {pf['chapter']}] {pf['source']} ({pf['source_type']}) -[{pf['relation']}]-> "
                f"{pf['target']} ({pf['target_type']}) | Evidence: \"{pf['evidence']}\""
            )

        new_facts_summary = []
        for ne in new_extraction.edges:
            new_facts_summary.append(
                f"- [Chapter {chapter_no}] {ne.source} -[{ne.relation}]-> {ne.target} | Evidence: \"{ne.evidence}\""
            )
        for nn in new_extraction.nodes:
            new_facts_summary.append(
                f"- Node: {nn.name} ({nn.type}) - {nn.description}"
            )

        established_blocks = []
        if notes_summary:
            established_blocks.append("--- ESTABLISHED ENTITY DESCRIPTIONS & NOTES ---\n" + "\n".join(notes_summary))
        if prior_facts_summary:
            established_blocks.append("--- ESTABLISHED RELATIONSHIPS ---\n" + "\n".join(prior_facts_summary))
        established_content = "\n\n".join(established_blocks) if established_blocks else "None"

        prompt = (
            f"You are a narrative consistency and continuity checker for a serialized story.\n"
            f"Compare existing established facts from prior chapters against newly extracted facts in Chapter {chapter_no}.\n\n"
            f"{established_content}\n\n"
            f"--- NEW FACTS & DESCRIPTIONS (Chapter {chapter_no}) ---\n"
            + "\n".join(new_facts_summary) + "\n\n"
            "Instructions:\n"
            "1. Detect any direct narrative contradictions, impossible status changes (e.g. character age mismatch, someone dead acting alive without explanation, contradictory family relations, contradictory whereabouts or past events).\n"
            "2. Distinguish natural plot progression from real continuity contradictions.\n"
            "3. If conflicts exist, list them with severity (high: plot-breaking/direct contradiction, medium: status/attribute clash, low: minor discrepancy).\n"
            "4. If there are no contradictions, set has_conflicts=false."
        )

        try:
            client = get_client()
            resp = client.chat.completions.parse(
                model=MODEL,
                messages=[{"role": "user", "content": prompt}],
                response_format=ConflictAnalysis,
                max_completion_tokens=4000,
                reasoning_effort="low",
            )
            llm_result = resp.choices[0].message.parsed
            if llm_result:
                all_conflicts = structural_conflicts + llm_result.conflicts
                return ConflictAnalysis(
                    has_conflicts=len(all_conflicts) > 0,
                    summary=llm_result.summary,
                    conflicts=all_conflicts,
                )
        except Exception as e:
            err_msg = f"LLM CONFLICT CHECK FAILED: {type(e).__name__}: {e}"
            print(f"\n[error] {err_msg}")
            return ConflictAnalysis(
                has_conflicts=True,
                summary=err_msg,
                conflicts=structural_conflicts + [
                    ConflictItem(
                        entity="SYSTEM",
                        prior_chapter=0,
                        prior_fact="N/A",
                        new_fact="N/A",
                        explanation=err_msg,
                        severity="high",
                    )
                ],
            )

        return ConflictAnalysis(
            has_conflicts=len(structural_conflicts) > 0,
            summary="Structural checks completed.",
            conflicts=structural_conflicts,
        )

    def save_chapter_and_graph(self, ex: Extraction, chapter_no: int, source_file: str, conflicts: list[ConflictItem]):
        self.conn.execute(
            "CREATE (:Chapter {id: $id, title: $title, source_file: $source_file})",
            {"id": chapter_no, "title": f"Chapter {chapter_no}", "source_file": source_file}
        )

        existing_entities = self.get_existing_entities()
        for n in ex.nodes:
            if n.name in existing_entities:
                prev = existing_entities[n.name]
                merged_aliases = list(set(prev["aliases"] + n.aliases))
                self.conn.execute(
                    "MATCH (e:Entity {name: $name}) SET e.last_seen = $last_seen, e.aliases = $aliases",
                    {"name": n.name, "last_seen": chapter_no, "aliases": merged_aliases}
                )
            else:
                self.conn.execute(
                    "CREATE (:Entity {name: $name, type: $type, description: $description, aliases: $aliases, first_seen: $first_seen, last_seen: $last_seen})",
                    {
                        "name": n.name,
                        "type": n.type,
                        "description": n.description,
                        "aliases": n.aliases,
                        "first_seen": chapter_no,
                        "last_seen": chapter_no,
                    }
                )
            self.add_note(n.name, chapter_no, n.description)

        inserted_edges = 0
        for e in ex.edges:
            res = self.conn.execute(
                """
                MATCH (s:Entity {name: $source}), (t:Entity {name: $target})
                CREATE (s)-[:RelatedTo {relation: $relation, evidence: $evidence, chapter: $chapter}]->(t)
                RETURN s.name
                """,
                {
                    "source": e.source,
                    "target": e.target,
                    "relation": e.relation,
                    "evidence": e.evidence,
                    "chapter": chapter_no,
                }
            )
            if res.has_next():
                inserted_edges += 1
            else:
                print(f"[warn] Failed to insert edge in DB (endpoints not found): {e.source} -[{e.relation}]-> {e.target}")

        if inserted_edges < len(ex.edges):
            print(f"[warn] Only {inserted_edges}/{len(ex.edges)} edges inserted into database.")

        for c in conflicts:
            if c.entity == "SYSTEM":
                continue
            rec_id = str(uuid.uuid4())[:8]
            self.conn.execute(
                """
                CREATE (:ConflictRecord {
                    id: $id,
                    chapter: $chapter,
                    entity: $entity,
                    prior_chapter: $prior_chapter,
                    prior_fact: $prior_fact,
                    new_fact: $new_fact,
                    explanation: $explanation,
                    severity: $severity
                })
                """,
                {
                    "id": rec_id,
                    "chapter": chapter_no,
                    "entity": c.entity,
                    "prior_chapter": c.prior_chapter,
                    "prior_fact": c.prior_fact,
                    "new_fact": c.new_fact,
                    "explanation": c.explanation,
                    "severity": c.severity,
                }
            )

    def export_pyvis(self, output_path: str = "output/graph.html"):
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        g = nx.MultiDiGraph()

        res_nodes = self.conn.execute("MATCH (e:Entity) RETURN e.name, e.type, e.description, e.aliases, e.first_seen, e.last_seen")
        while res_nodes.has_next():
            row = res_nodes.get_next()
            g.add_node(
                row[0],
                type=row[1],
                description=row[2],
                aliases=", ".join(row[3]) if row[3] else "none",
                first_seen=row[4],
                last_seen=row[5],
            )

        res_edges = self.conn.execute("MATCH (s:Entity)-[r:RelatedTo]->(t:Entity) RETURN s.name, t.name, r.relation, r.evidence, r.chapter")
        while res_edges.has_next():
            row = res_edges.get_next()
            g.add_edge(
                row[0],
                row[1],
                relation=row[2],
                evidence=row[3],
                chapter=row[4],
            )

        net = Network(directed=True, height="750px", width="100%", bgcolor="#ffffff")
        for n, d in g.nodes(data=True):
            title = f"<b>{n}</b> ({d.get('type')})<br>{d.get('description')}<br><i>Aliases: {d.get('aliases')}</i><br>Chapters: {d.get('first_seen')}-{d.get('last_seen')}"
            net.add_node(n, label=n, title=title, group=d.get("type"))

        for s, t, d in g.edges(data=True):
            title = f"<b>{d.get('relation')}</b> (Ch {d.get('chapter')})<br><i>Quote: \"{d.get('evidence')}\"</i>"
            net.add_edge(s, t, label=f"{d.get('relation')} [Ch {d.get('chapter')}]", title=title)

        net.write_html(output_path)
        print(f"[4/4] Graph visualization saved to {output_path} ({g.number_of_nodes()} nodes, {g.number_of_edges()} edges)")


def split_chapters(text: str) -> list[tuple[int, str, str]]:
    """Splits a text into (chapter_number, chapter_title, chapter_text)."""
    pattern = re.compile(r"^(CHAPTER\s+(?:[A-Za-z]+|[0-9]+)[:\s]*(.*?))\s*$", re.MULTILINE | re.IGNORECASE)
    matches = list(pattern.finditer(text))
    if not matches:
        return [(1, "Chapter 1", text)]

    word_to_num = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
        "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20,
    }
    chapters = []
    for i, m in enumerate(matches):
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        header = m.group(1).strip()
        ch_text = text[start:end].strip()

        num_match = re.search(r"CHAPTER\s+([A-Za-z0-9]+)", header, re.IGNORECASE)
        if num_match:
            val = num_match.group(1).lower()
            num = word_to_num.get(val, int(val) if val.isdigit() else (i + 1))
        else:
            num = i + 1
        chapters.append((num, header, ch_text))
    return chapters


def process_chapter_text(text: str, chapter_no: int, source_name: str, kg: Optional[KuzuGraph] = None):
    if kg is None:
        kg = KuzuGraph(DB_PATH)

    print("=" * 70)
    print(f"PROCESSING CHAPTER {chapter_no} (Source: {source_name})")
    print("=" * 70)

    # Wipe previously stored data for this chapter if re-running
    kg.wipe_chapter(chapter_no)

    existing_entities = kg.get_existing_entities()
    extraction = extract_chapter(text, chapter_no, existing_entities=existing_entities)
    print(f"Extracted {len(extraction.nodes)} nodes and {len(extraction.edges)} edges.")

    print(f"\n[2/4] Checking conflicts against prior chapters in Kùzu DB ({DB_PATH})...")
    conflict_report = kg.check_conflicts(extraction, chapter_no)

    if conflict_report.has_conflicts:
        print("\n" + "!" * 60)
        print(f"⚠️  CONFLICTS DETECTED in Chapter {chapter_no} ({len(conflict_report.conflicts)} conflict(s))")
        print("!" * 60)
        for idx, c in enumerate(conflict_report.conflicts, 1):
            print(f"\n[{idx}] Severity: {c.severity.upper()} | Entity: {c.entity}")
            print(f"    - Prior (Ch {c.prior_chapter}): {c.prior_fact}")
            print(f"    - New   (Ch {chapter_no}): {c.new_fact}")
            print(f"    - Explanation: {c.explanation}")

        os.makedirs("output", exist_ok=True)
        conflict_file = f"output/conflicts_chapter_{chapter_no}.json"
        with open(conflict_file, "w", encoding="utf-8") as f:
            json.dump(conflict_report.model_dump(), f, indent=2)
        print(f"\nFull conflict report written to {conflict_file}")
    else:
        print(f"✅ No conflicts detected! {conflict_report.summary}")

    print(f"\n[3/4] Ingesting Chapter {chapter_no} into Kùzu database...")
    kg.save_chapter_and_graph(extraction, chapter_no, source_name, conflict_report.conflicts)
    print("Database updated successfully.")

    kg.export_pyvis("output/graph.html")


def process_single_chapter(path: str, chapter_no: int):
    if not os.path.exists(path):
        print(f"Error: file not found: {path}")
        sys.exit(1)
    text = open(path, encoding="utf-8").read()
    process_chapter_text(text, chapter_no, path)


def process_file_auto(path: str):
    if not os.path.exists(path):
        print(f"Error: file not found: {path}")
        sys.exit(1)
    text = open(path, encoding="utf-8").read()
    chapters = split_chapters(text)
    kg = KuzuGraph(DB_PATH)

    print(f"Found {len(chapters)} chapter(s) in {path}:")
    for num, header, _ in chapters:
        print(f"  - Chapter {num}: {header}")

    for num, header, ch_text in chapters:
        process_chapter_text(ch_text, num, f"{path} ({header})", kg=kg)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python main.py <chapter_file> [chapter_number]")
        print("Example 1: python main.py story.txt        (processes all chapters in story.txt)")
        print("Example 2: python main.py chapter1.txt 1   (processes chapter 1)")
        print("Example 3: python main.py chapter2.txt 2   (processes chapter 2 and checks conflicts)")
        sys.exit(1)

    file_path = sys.argv[1]
    if len(sys.argv) >= 3:
        chapter_num = int(sys.argv[2])
        process_single_chapter(file_path, chapter_num)
    else:
        process_file_auto(file_path)
