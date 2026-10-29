import json
from typing import Any, Dict, List
from config import WRITER_TEMPERATURE
from llm import call_llm, extract_json, log_event

WRITER_MASTER_SYSTEM = """You are the Grand Author and Master Technical Educator.
Your task is to write an exhaustive, textbook-grade, masterclass Markdown chapter for a comprehensive technical guide.

NON-NEGOTIABLE STANDARDS:
1. Ground-Zero Micro Foundations: Never assume prior domain knowledge. Explain even the smallest conceptual building block from first principles with intuitive analogies.
2. Complete Mathematical Rigor: Provide explicit mathematical formulas (LaTeX), state definitions, matrix representations, derivations, and proofs.
3. Total Practicality & Code: Every section MUST include concrete, 100% runnable Python code (e.g. from scratch or standard libraries). NEVER use placeholder comments like '# TODO' or '# Left as exercise'.
4. Practice Drills & Step-by-Step Labs: Provide real practice problems ranging from easy to challenging, accompanied by fully worked solutions and explanations.
5. Zero Hand-Waving: Do not summarize or gloss over difficult topics. If a mechanism exists, detail its mechanics, constraints, and edge cases.
6. Clean Formatting: Use Markdown headers, tables, ASCII/Mermaid circuit or state diagrams, bold highlights, and code blocks with syntax highlighting.
"""

SYLLABUS_ARCHITECT_SYSTEM = """You are the Lead Curriculum Architect on the High LLM Council.
Given a topic, design a 5-module exhaustive curriculum structure that guides a learner from absolute ground zero to frontier research and hands-on mastery.

The 5 modules MUST cover:
1. Module 1: Foundations, Micro-Primitives & Intuitive Groundwork (The absolute basics, down to the smallest detail, intuitive mental models, zero-assumption breakdown)
2. Module 2: Formal Mathematics, State Mechanics & Theoretical Core (Linear algebra, formal operators, state spaces, proofs, exact physical or algorithmic transformations)
3. Module 3: Intermediate Protocols, Core Algorithms & Architecture (Standard algorithms, protocols, intermediate mechanics, workflows)
4. Module 4: Advanced Frontiers, Physical Realities & Complex Engineering (Noise, error correction, hardware implementations, limitations, frontier research)
5. Module 5: The Ultimate Practice Lab & Mastery Workshop (Runnable pure-python simulation from scratch, progressive drills with full solutions, step-by-step experiment instructions)

Output ONLY a JSON object in this format:
{
  "topic": "topic name",
  "modules": [
    {
      "id": 1,
      "title": "Module Title",
      "level": "Basic | Intermediate | Advanced | Practical Lab",
      "scope": "Comprehensive description of everything to be covered in this module",
      "key_subtopics": [
        "Pillar 1: specific concept",
        "Pillar 2: specific concept",
        "Pillar 3: specific concept",
        "Pillar 4: specific concept"
      ]
    }
  ]
}
NOTE: Limit 'key_subtopics' to exactly 4 to 6 critical pillars per module so each can be taught in thorough depth without overloading output limits.
"""


def generate_curriculum_blueprint(topic: str) -> Dict[str, Any]:
    """Generates the structured 5-module curriculum for the topic."""
    prompt = f"Design an exhaustive, master-tier 5-module curriculum for the topic: '{topic}'."
    raw = call_llm(
        instructions=SYLLABUS_ARCHITECT_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )
    blueprint = extract_json(raw)
    log_event("curriculum_generated", {"topic": topic, "blueprint": blueprint})
    return blueprint


def draft_module(
    topic: str,
    module: Dict[str, Any],
) -> str:
    """Drafts the initial exhaustive content for a specific module."""
    user_prompt = f"""Write the complete, exhaustive chapter for:
Topic: {topic}
Module {module['id']}: {module['title']} (Level: {module['level']})
Scope: {module['scope']}
Required Subtopics to Cover in Depth:
{chr(10).join(f"- {s}" for s in module.get('key_subtopics', []))}

REQUIREMENTS:
- Teach everything thoroughly. Explain even very small details.
- Include deep explanations, formal mathematical equations, intuitive analogies, ASCII/Mermaid diagrams, and full runnable Python code.
- If this module includes practice exercises, include complete practice problem statements AND step-by-step solutions.
- Do NOT abbreviate or write placeholders. Produce a full, in-depth text.
"""
    draft = call_llm(
        instructions=WRITER_MASTER_SYSTEM,
        messages=[{"role": "user", "content": user_prompt}],
        temperature=WRITER_TEMPERATURE,
    )
    return draft


def revise_module(
    topic: str,
    module: Dict[str, Any],
    current_draft: str,
    chair_directive: str,
    round_no: int,
) -> str:
    """Revises and expands the module draft based on the Council Chair's synthesized directives."""
    user_prompt = f"""You are revising Module {module['id']}: {module['title']} for the topic '{topic}'.
This is Revision Round {round_no}.

The High LLM Council has reviewed your previous draft and issued this authoritative directive:
=== COUNCIL DIRECTIVE ===
{chair_directive}
=========================

=== CURRENT DRAFT ===
{current_draft}
=====================

INSTRUCTIONS FOR REVISION:
1. Retain everything that is already strong and accurate in the draft.
2. Expand the text to address EVERY deficiency, missing element, and critique demanded by the Council.
3. Integrate missing math, deeper micro-explanations, complete code implementations, and practice exercises as demanded.
4. Output the complete revised chapter in clean Markdown (no conversational chatter).
"""
    revised = call_llm(
        instructions=WRITER_MASTER_SYSTEM,
        messages=[{"role": "user", "content": user_prompt}],
        temperature=WRITER_TEMPERATURE,
    )
    return revised
