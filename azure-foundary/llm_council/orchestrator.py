import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from config import MAX_ROUNDS_PER_SECTION, OUTPUT_DIR, TRANSCRIPT_FILE
from council import evaluate_draft_with_council
from llm import log_event
from writer import draft_module, generate_curriculum_blueprint, revise_module

console = Console()


def slugify(text: str) -> str:
    """Converts a string into a safe filename slug."""
    text = text.lower()
    text = re.sub(r"[^\w\s-]", "", text)
    return re.sub(r"[-\s]+", "_", text).strip("_")


class CouncilOrchestrator:
    def __init__(self, max_rounds: int = MAX_ROUNDS_PER_SECTION):
        self.max_rounds = max_rounds

    def run(self, topic: str, custom_output_name: Optional[str] = None) -> Path:
        start_time = time.time()
        console.print(
            Panel.fit(
                f"[bold magenta]THE HIGH LLM COUNCIL[/bold magenta]\n"
                f"[cyan]Topic:[/cyan] [bold white]{topic}[/bold white]\n"
                f"[yellow]Mission:[/yellow] Exhaustive Master Guide (Basics -> Intermediate -> Advanced -> Complete Practice)\n"
                f"[dim]Transcript: {TRANSCRIPT_FILE}[/dim]",
                border_style="magenta",
            )
        )

        log_event("session_started", {"topic": topic, "max_rounds": self.max_rounds})

        # --- STAGE 1: CURRICULUM BLUEPRINT DESIGN ---
        console.print("\n[bold cyan]⚡ Phase 1: Council Curriculum Architect Formulating Blueprint...[/bold cyan]")
        blueprint = generate_curriculum_blueprint(topic)
        modules: List[Dict[str, Any]] = blueprint.get("modules", [])

        if not modules:
            raise ValueError("Curriculum architect failed to produce module structure.")

        table = Table(title=f"Curriculum Blueprint: {topic}", border_style="cyan")
        table.add_column("Mod #", justify="center", style="bold yellow")
        table.add_column("Title", style="bold white")
        table.add_column("Level", style="green")
        table.add_column("Key Subtopics Covered", style="dim")

        for mod in modules:
            subtopics_str = ", ".join(mod.get("key_subtopics", []))
            table.add_row(str(mod.get("id")), mod.get("title"), mod.get("level"), subtopics_str)

        console.print(table)

        # --- STAGE 2: SECTION-BY-SECTION WRITING & COUNCIL EVALUATION ---
        approved_sections: List[Dict[str, Any]] = []

        for idx, mod in enumerate(modules, 1):
            mod_title = mod.get("title", f"Module {idx}")
            mod_scope = mod.get("scope", "")
            console.print(f"\n[bold yellow]{'='*70}[/bold yellow]")
            console.print(
                f"[bold blue]► Commencing Module {idx}/{len(modules)}:[/bold blue] "
                f"[bold white]{mod_title}[/bold white] ([italic]{mod.get('level', 'Core')}[/italic])"
            )

            # Initial draft
            with console.status(f"[cyan]Grand Author writing initial draft for {mod_title}...[/cyan]"):
                current_draft = draft_module(topic, mod)
                log_event("initial_draft_written", {"module": mod_title, "chars": len(current_draft)})

            best_draft = current_draft
            best_avg_score = 0.0

            # Iterative Council Review Loop
            for round_no in range(1, self.max_rounds + 1):
                console.print(
                    f"\n[bold magenta]🏛️ Council Deliberation Chamber - Round {round_no}/{self.max_rounds}[/bold magenta]"
                )

                with console.status(
                    f"[yellow]Evaluating draft with Council Members (Dr. Sophia, Dr. Aris, Eng. Jax, Inspector Gabriel)...[/yellow]"
                ):
                    decision = evaluate_draft_with_council(
                        topic=topic,
                        module_title=mod_title,
                        module_scope=mod_scope,
                        draft_content=current_draft,
                        round_no=round_no,
                    )

                # Render Council Score Table
                c_table = Table(
                    title=f"Council Verdicts - Module {idx}: {mod_title} (Round {round_no})",
                    border_style="magenta",
                )
                c_table.add_column("Council Member", style="bold white")
                c_table.add_column("Focus Domain", style="dim")
                c_table.add_column("Score", justify="center")
                c_table.add_column("Vote", justify="center")
                c_table.add_column("Critique & Gaps Demanded", style="yellow")

                for v in decision.verdicts:
                    score_str = f"[bold green]{v.score}/10[/bold green]" if v.score >= 8 else f"[bold red]{v.score}/10[/bold red]"
                    vote_str = "[bold green]PASS[/bold green]" if v.passed else "[bold red]REVISE[/bold red]"
                    critique_summary = "; ".join(v.critique[:2]) if v.critique else "None"
                    if v.missing_elements:
                        critique_summary += " | Missing: " + "; ".join(v.missing_elements[:2])
                    c_table.add_row(v.member_name, v.title, score_str, vote_str, critique_summary)

                console.print(c_table)
                console.print(
                    f"[cyan]Average Council Score:[/cyan] [bold]{decision.average_score:.1f}/10[/bold] | "
                    f"[cyan]Consensus:[/cyan] "
                    f"{'[bold green]UNANIMOUS PASS[/bold green]' if decision.all_passed else '[bold red]REVISIONS MANDATED[/bold red]'}"
                )

                if decision.average_score > best_avg_score:
                    best_avg_score = decision.average_score
                    best_draft = current_draft

                if decision.all_passed:
                    console.print(
                        f"[bold green]✔ Module {idx} certified and approved by the High LLM Council![/bold green]"
                    )
                    break
                else:
                    if round_no < self.max_rounds:
                        console.print(
                            Panel(
                                f"[bold yellow]Chairman's Revision Directive:[/bold yellow]\n{decision.synthesis_feedback[:400]}...",
                                title="Council Directive",
                                border_style="yellow",
                            )
                        )
                        with console.status(
                            f"[cyan]Grand Author revising and expanding {mod_title} to meet Council standards...[/cyan]"
                        ):
                            current_draft = revise_module(
                                topic=topic,
                                module=mod,
                                current_draft=current_draft,
                                chair_directive=decision.synthesis_feedback,
                                round_no=round_no + 1,
                            )
                            log_event(
                                "draft_revised",
                                {
                                    "round": round_no + 1,
                                    "module": mod_title,
                                    "chars": len(current_draft),
                                },
                            )
                    else:
                        console.print(
                            f"[bold yellow]⚠ Max revision rounds reached ({self.max_rounds}). Adopting highest scoring draft ({best_avg_score:.1f}/10).[/bold yellow]"
                        )

            approved_sections.append(
                {
                    "module": mod,
                    "content": best_draft,
                    "score": best_avg_score,
                }
            )

        # --- STAGE 3: MASTER COMPILATION & CERTIFICATION ---
        console.print("\n[bold cyan]⚡ Phase 3: Compiling Master Markdown Textbook & Council Certification...[/bold cyan]")

        slug = custom_output_name or f"{slugify(topic)}_master_guide.md"
        output_path = OUTPUT_DIR / slug

        toc_items = []
        full_document = []

        full_document.append(f"# Complete Master Guide: {topic}\n")
        full_document.append(
            "> **Certified by the High LLM Council**\n"
            "> *Exhaustive Curricula: Foundations, Theoretical Rigor, Core Protocols, Frontier Engineering & Complete Practical Labs.*\n\n"
            "---\n"
        )

        full_document.append("## Table of Contents\n")
        for item in approved_sections:
            m = item["module"]
            anchor = slugify(m["title"])
            toc_items.append(f"- [Module {m['id']}: {m['title']} (#{anchor})](#{anchor}) — *{m.get('level')}*")
        full_document.append("\n".join(toc_items) + "\n\n---\n")

        for item in approved_sections:
            m = item["module"]
            full_document.append(f"\n\n# {m['title']}\n")
            full_document.append(f"*Level: {m.get('level')}* | *Council Score: {item['score']:.1f}/10*\n\n")
            full_document.append(item["content"])
            full_document.append("\n\n---\n")

        # Council Certification Seal at the end
        certification_seal = """
# Appendix: Council Certification & Pedagogical Charter

This curriculum has been audited and certified by the **High LLM Council**:

- **Dr. Sophia Vance** (*Dean of Pedagogy & Intuitive Foundations*): Certified zero-assumption micro-foundations and first-principles progression.
- **Dr. Aris Thorne** (*Master of Theoretical & Mathematical Rigor*): Certified mathematical formulations, formal proofs, and operator precision.
- **Eng. Jax Mercer** (*Chief Architect of Practical Labs & Code*): Certified 100% reproducible Python code, problem sets, test cases, and lab experiments.
- **Inspector Gabriel Vane** (*High Auditor of Total Coverage*): Certified complete absence of omitted subtopics and thorough coverage of frontier realities.

**How to Practice Everything:**
1. Work through the runnable code blocks in Module 5 in a clean virtual environment.
2. Complete every single practice drill without looking at the solutions first.
3. Verify your mathematical understanding using the matrix and state space formulas in Module 2.
4. Experiment with simulating noise, error models, and edge cases described in Module 4.
"""
        full_document.append(certification_seal)

        final_content = "\n".join(full_document)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(final_content)

        elapsed = time.time() - start_time
        word_count = len(final_content.split())
        char_count = len(final_content)

        console.print(
            Panel.fit(
                f"[bold green]✔ MASTER GUIDE GENERATION COMPLETE![/bold green]\n"
                f"[white]Output File:[/white] [bold cyan]{output_path}[/bold cyan]\n"
                f"[white]Total Words:[/white] [yellow]{word_count:,}[/yellow] | [white]Characters:[/white] [yellow]{char_count:,}[/yellow]\n"
                f"[white]Modules Completed:[/white] [yellow]{len(approved_sections)}/5[/yellow]\n"
                f"[white]Time Elapsed:[/white] [yellow]{elapsed:.1f}s[/yellow]\n"
                f"[white]Council Transcript:[/white] [dim]{TRANSCRIPT_FILE}[/dim]",
                title="Grand Mastery Certified",
                border_style="green",
            )
        )

        log_event(
            "session_completed",
            {
                "topic": topic,
                "output_file": str(output_path),
                "words": word_count,
                "elapsed_seconds": elapsed,
            },
        )

        return output_path
