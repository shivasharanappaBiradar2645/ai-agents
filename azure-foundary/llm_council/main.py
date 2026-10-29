#!/usr/bin/env python3
import argparse
import sys
from pathlib import Path
from rich.console import Console
from rich.prompt import Prompt

# Ensure local imports work when running directly
current_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(current_dir))

from config import MAX_ROUNDS_PER_SECTION
from orchestrator import CouncilOrchestrator

console = Console()


def parse_args():
    parser = argparse.ArgumentParser(
        description="The High LLM Council: Generates exhaustive, masterclass technical guides across Basic, Intermediate, Advanced, and Practice Labs."
    )
    parser.add_argument(
        "--topic",
        "-t",
        type=str,
        default=None,
        help="The technical topic to master (e.g. 'Quantum Computing', 'Distributed Consensus & Raft', 'Transformers from Scratch').",
    )
    parser.add_argument(
        "--rounds",
        "-r",
        type=int,
        default=MAX_ROUNDS_PER_SECTION,
        help=f"Maximum critique and revision rounds per module (default: {MAX_ROUNDS_PER_SECTION}).",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default=None,
        help="Optional custom filename for the output markdown file (e.g. 'quantum_computing.md').",
    )
    parser.add_argument(
        "--fast",
        action="store_true",
        help="Fast mode: uses gpt-4.1-mini for rapid generation (1-2 mins). Default is gpt-6-astra.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    topic = args.topic

    if not topic:
        console.print("[bold magenta]Welcome to the High LLM Council Guide Architect.[/bold magenta]")
        topic = Prompt.ask("[bold cyan]Enter the topic you wish to master completely[/bold cyan]", default="Quantum Computing")

    topic = topic.strip()
    if not topic:
        console.print("[bold red]Error:[/bold red] Topic cannot be empty.")
        sys.exit(1)

    import config
    import llm
    if args.fast:
        config.DEFAULT_MODEL = "gpt-4.1-mini"
        llm.DEFAULT_MODEL = "gpt-4.1-mini"
        console.print("[bold yellow]⚡ FAST MODE ACTIVE: Using gpt-4.1-mini for high-speed generation.[/bold yellow]\n")
    else:
        console.print(f"[bold magenta]🧠 DEEP MODE ACTIVE: Using {config.DEFAULT_MODEL} for maximum depth.[/bold magenta]\n")

    orchestrator = CouncilOrchestrator(max_rounds=args.rounds)
    try:
        output_file = orchestrator.run(topic=topic, custom_output_name=args.output)
        console.print(f"\n[bold green]Guide successfully generated at:[/bold green] {output_file}")
    except KeyboardInterrupt:
        console.print("\n[bold red]Interrupted by user. Exiting council session...[/bold red]")
        sys.exit(130)
    except Exception as e:
        console.print(f"\n[bold red]Council Session Error:[/bold red] {e}")
        raise e


if __name__ == "__main__":
    main()
