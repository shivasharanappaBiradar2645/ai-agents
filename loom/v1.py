import sys, os, json, re
import networkx as nx
import openai
from pydantic import BaseModel
from pyvis.network import Network
from dotenv import load_dotenv
from typing import Literal

load_dotenv()
client = openai.OpenAI(
    api_key=os.environ["GROQKEYy"],
    base_url="https://api.groq.com/openai/v1",
)
MODEL = "openai/gpt-oss-120b"



class Node(BaseModel):
    name: str
    aliases: list[str]   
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

def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def clean(data: Extraction, text: str) -> Extraction:
    lookup = {}
    for n in data.nodes:
        lookup[n.name.lower()] = n.name
        for a in n.aliases:
            lookup.setdefault(a.lower(), n.name)

    src = norm(text)
    good = []
    for e in data.edges:
        s = lookup.get(e.source.lower())
        t = lookup.get(e.target.lower())
        if not s or not t:
            print(f"[warn] dropped (unknown node): {e.source} -[{e.relation}]-> {e.target}")
            continue
        if norm(e.evidence) not in src:
            print(f"[warn] evidence not verbatim: {s} -[{e.relation}]-> {t}")
        good.append(e.model_copy(update={"source": s, "target": t}))
    return Extraction(nodes=data.nodes, edges=good)

def extract(chapter_text: str, chapter_no: int) -> Extraction:
    resp = client.chat.completions.parse(
        model=MODEL,
        max_completion_tokens=8000,
        reasoning_effort="low",
        messages=[{
            "role": "user",
            "content": (
               f"Chapter {chapter_no}. Build a knowledge graph from this text.\n"
"Rules:\n"
"- Create a node for every person, place, organization, event, AND important "
"concept (e.g. amnesia, memory, the analogies the characters use). "
"Skip only trivial props.\n"
"- Every edge endpoint MUST be listed in nodes. If an edge needs an entity, add it as a node first.\n"
"- Record family and social relations when stated (parent_of, classmate_of, etc).\n"
"- Only record what the text explicitly states. No interpretation or inference.\n"
"- relation: short lowercase snake_case, reuse the same name for the same meaning.\n"
"- evidence: one short contiguous quote copied exactly from the text.\n"
"- aliases: other names used for the entity, not the name itself.\n\n"
+ chapter_text
            ),
        }],
        response_format=Extraction,
    )
    msg = resp.choices[0].message
    if msg.parsed is None:
        raise RuntimeError(f"Parse failed. finish_reason={resp.choices[0].finish_reason}, "
                           f"refusal={msg.refusal}")
    return clean(msg.parsed,chapter_text)


def build_graph(ex: Extraction, chapter_no: int) -> nx.DiGraph:
    g = nx.MultiDiGraph()
    for n in ex.nodes:
        g.add_node(n.name, type=n.type, description=n.description,
                   first_seen=chapter_no)
    for e in ex.edges:
        g.add_edge(e.source, e.target, relation=e.relation,
                   evidence=e.evidence, chapter=chapter_no)
    return g


def draw(g: nx.MultiDiGraph, path="output/graph.html"):
    net = Network(directed=True, height="700px", width="100%")
    for n, d in g.nodes(data=True):
        net.add_node(n, label=n, title=d["description"], group=d["type"])
    for s, t, d in g.edges(data=True):
        net.add_edge(s, t, label=d["relation"], title=d["evidence"])
    net.write_html(path)


if __name__ == "__main__":
    path, chapter_no = sys.argv[1], int(sys.argv[2])
    text = open(path, encoding="utf-8").read()
    ex = extract(text, chapter_no)
    print(json.dumps(ex.model_dump(), indent=2))
    g = build_graph(ex, chapter_no)
    draw(g)
    print(f"\n{g.number_of_nodes()} nodes, {g.number_of_edges()} edges -> graph.html")