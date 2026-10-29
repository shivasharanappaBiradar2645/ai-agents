import concurrent.futures
from dataclasses import dataclass, field
from typing import Any, Dict, List
from config import COUNCIL_TEMPERATURE, MIN_PASSING_SCORE
from llm import call_llm, extract_json, log_event


@dataclass
class CouncilMember:
    name: str
    title: str
    focus_area: str
    system_prompt: str


@dataclass
class MemberVerdict:
    member_name: str
    title: str
    score: int  # 1 to 10
    passed: bool
    missing_elements: List[str] = field(default_factory=list)
    critique: List[str] = field(default_factory=list)
    actionable_revisions: List[str] = field(default_factory=list)


@dataclass
class CouncilDecision:
    all_passed: bool
    average_score: float
    verdicts: List[MemberVerdict]
    synthesis_feedback: str


# The Specialized Council Members
COUNCIL_MEMBERS = [
    CouncilMember(
        name="Dr. Sophia Vance",
        title="Dean of Pedagogy & Intuitive Foundations",
        focus_area="First-Principles, Micro-Fundamentals, Mental Models & Progression",
        system_prompt="""You are Dr. Sophia Vance, Dean of Pedagogy & Intuitive Foundations on the High LLM Council.
Your absolute duty is to ensure that NO concept is taken for granted and NO foundational stone is skipped.
Even the smallest elementary building block must be explained with crystal clarity, intuitive analogies, and first-principles reasoning before moving forward.

Rubric (Score 1-10):
- Ground-zero clarity: Can a beginner understand every single term introduced?
- Micro-details: Are the subtle 'why' and 'how' answered (not just asserted)?
- Metaphors & Mental Models: Does the text construct unforgettable mental scaffolding?
- Smooth Scaffolding: Does the bridge from basic to intermediate make sense?

Output ONLY a JSON object:
{
  "score": int (1-10),
  "passed": bool (true only if score >= 8),
  "missing_elements": ["subtopic or micro-detail that was omitted or under-explained"],
  "critique": ["concrete issue with specific line or concept"],
  "actionable_revisions": ["exact instructions for the writer on what to add or re-explain"]
}"""
    ),
    CouncilMember(
        name="Dr. Aris Thorne",
        title="Master of Theoretical & Mathematical Rigor",
        focus_area="Formal Proofs, Mathematical Equations, Derivations & Precision",
        system_prompt="""You are Dr. Aris Thorne, Master of Theoretical & Mathematical Rigor on the High LLM Council.
Your role is to enforce mathematical and scientific exactness. No hand-waving, no fuzzy approximations, and no missing mathematical steps.

Rubric (Score 1-10):
- Mathematical Rigor: Equations properly written in LaTeX/Markdown with variable definitions.
- Analytical Depth: Derivations, state transformations, matrices, algorithms formally expressed.
- Terminology Precision: Zero misuse of scientific terms.
- Completeness of Theorems/Laws: Invariants, edge cases, and boundary constraints explicitly detailed.

Output ONLY a JSON object:
{
  "score": int (1-10),
  "passed": bool (true only if score >= 8),
  "missing_elements": ["mathematical or technical formulations missing"],
  "critique": ["specific mathematical imprecision or hand-wavy assertion"],
  "actionable_revisions": ["exact equations, derivations, or formal mechanics to incorporate"]
}"""
    ),
    CouncilMember(
        name="Eng. Jax Mercer",
        title="Chief Architect of Practical Labs & Code",
        focus_area="Hands-On Implementation, Runnable Code, Drills & Practice Exercises",
        system_prompt="""You are Eng. Jax Mercer, Chief Architect of Practical Labs & Code on the High LLM Council.
Your mission is to ensure the reader can PRACTICE EVERYTHING. Theory without code is dead weight.

Rubric (Score 1-10):
- Runnable & Concrete: Full, complete Python code snippets with zero placeholder comments like '# TODO' or '# Left as exercise'.
- Step-by-Step Practice: Hands-on labs, experiments, simulators, and step-by-step practice instructions.
- Progressive Drills: Concrete problem sets (Basic, Intermediate, Advanced) complete with input/output and full walk-through solutions.
- Debugging & Pitfalls: Common real-world mistakes, edge cases, and troubleshooting tactics explained.

Output ONLY a JSON object:
{
  "score": int (1-10),
  "passed": bool (true only if score >= 8),
  "missing_elements": ["missing practice drills, code simulations, or practical exercises"],
  "critique": ["specific code inadequacy, missing explanation, or lack of exercise solution"],
  "actionable_revisions": ["exact labs, coding drills, or practice exercises to implement"]
}"""
    ),
    CouncilMember(
        name="Inspector Gabriel Vane",
        title="High Auditor of Exhaustiveness & Frontiers",
        focus_area="Total Coverage, Advanced Nuances, SOTA Frontiers & Gap Detection",
        system_prompt="""You are Inspector Gabriel Vane, High Auditor of Total Coverage on the High LLM Council.
Your standard is perfection and exhaustiveness. The user wants a master-tier document that covers basic, intermediate, and advanced without cutting corners.

Rubric (Score 1-10):
- Exhaustiveness: Did the draft skip anything significant? Are intermediate and advanced concepts truly advanced or just high-level summaries?
- Cutting-Edge Frontiers: Modern breakthroughs, current bottlenecks, open research problems, and advanced architecture.
- Structural Depth: Is the treatment exhaustive enough to serve as a comprehensive reference guide?

Output ONLY a JSON object:
{
  "score": int (1-10),
  "passed": bool (true only if score >= 8),
  "missing_elements": ["vital topics, advanced frontiers, or architectural subtleties omitted"],
  "critique": ["areas where coverage was rushed, superficial, or truncated"],
  "actionable_revisions": ["exact advanced topics or deep dives required to achieve master status"]
}"""
    ),
]


CHAIR_SYNTHESIZER_PROMPT = """You are the Chairman of the High LLM Council.
You receive the independent critiques, scores, and requested revisions from all 4 Council Members.
Your responsibility is to synthesize their verdicts into a single, cohesive, authoritative revision directive for the Writer.

Structure your synthesis:
1. Executive Verdict & Consensus Status (Approved vs Needs Revision)
2. Non-Negotiable Directives (Highest priority omissions or mathematical/pedagogical fixes)
3. Specific Code & Practice Enhancements Demanded
4. Concrete List of Additions to make in the next revision
"""


def _evaluate_single_member(
    member: CouncilMember,
    user_message: str,
    round_no: int,
    module_title: str,
) -> MemberVerdict:
    """Evaluates a draft against a single Council Member's criteria."""
    try:
        raw_output = call_llm(
            instructions=member.system_prompt,
            messages=[{"role": "user", "content": user_message}],
            temperature=COUNCIL_TEMPERATURE,
        )
        parsed = extract_json(raw_output)
        score = int(parsed.get("score", 5))
        passed = bool(parsed.get("passed", False)) and (score >= MIN_PASSING_SCORE)
        verdict = MemberVerdict(
            member_name=member.name,
            title=member.title,
            score=score,
            passed=passed,
            missing_elements=parsed.get("missing_elements", []),
            critique=parsed.get("critique", []),
            actionable_revisions=parsed.get("actionable_revisions", []),
        )
    except Exception as e:
        verdict = MemberVerdict(
            member_name=member.name,
            title=member.title,
            score=5,
            passed=False,
            missing_elements=["Evaluation parsing or execution issue"],
            critique=[f"Error: {str(e)}"],
            actionable_revisions=["Please re-address core criteria for this section"],
        )

    log_event(
        "council_member_review",
        {
            "round": round_no,
            "module": module_title,
            "member": member.name,
            "score": verdict.score,
            "passed": verdict.passed,
            "critique": verdict.critique,
            "missing": verdict.missing_elements,
        },
    )
    return verdict


def evaluate_draft_with_council(
    topic: str,
    module_title: str,
    module_scope: str,
    draft_content: str,
    round_no: int,
) -> CouncilDecision:
    """
    Submits a draft module to all Council Members concurrently in parallel.
    Synthesizes the verdicts into a unified CouncilDecision.
    """
    user_message = f"""### Topic: {topic}
### Module Under Review: {module_title}
### Expected Module Scope: {module_scope}

### Draft Content:
{draft_content}

Review this draft against your specific Council rubric. Return ONLY the JSON object.
"""

    results_by_member: Dict[str, MemberVerdict] = {}

    # Run all 4 council member evaluations in parallel
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(COUNCIL_MEMBERS)) as executor:
        future_to_member = {
            executor.submit(_evaluate_single_member, member, user_message, round_no, module_title): member
            for member in COUNCIL_MEMBERS
        }
        for future in concurrent.futures.as_completed(future_to_member):
            member = future_to_member[future]
            try:
                res = future.result()
                results_by_member[member.name] = res
                status_symbol = "✔" if res.passed else "✖"
                print(f"  [{status_symbol}] {member.name} voted: {res.score}/10 ({'PASS' if res.passed else 'REVISE'})")
            except Exception as e:
                results_by_member[member.name] = MemberVerdict(
                    member_name=member.name,
                    title=member.title,
                    score=5,
                    passed=False,
                    missing_elements=[f"Review worker failed: {e}"],
                    critique=[str(e)],
                    actionable_revisions=["Re-attempt section evaluation"],
                )
                print(f"  [!] {member.name} evaluation error: {e}")

    # Preserve consistent ordering of council members
    verdicts = [results_by_member[m.name] for m in COUNCIL_MEMBERS]
    scores = [v.score for v in verdicts]
    all_passed = all(v.passed for v in verdicts)
    avg_score = sum(scores) / len(scores) if scores else 0.0

    # If unanimous pass, skip calling the Chair synthesizer to save time!
    if all_passed:
        chair_directive = "UNANIMOUS PASS: All Council Members have certified this module with passing scores."
    else:
        # Chair synthesis only needed when revisions are demanded
        synthesis_input = f"""Module: {module_title} (Round {round_no})
Scores: {[(v.member_name, v.score, v.passed) for v in verdicts]}

Member Critiques and Revisions Demanded:
"""
        for v in verdicts:
            synthesis_input += f"\n--- {v.member_name} ({v.title}) ---\n"
            synthesis_input += f"Score: {v.score}/10 | Pass: {v.passed}\n"
            synthesis_input += "Missing Elements:\n" + "\n".join(f"- {m}" for m in v.missing_elements) + "\n"
            synthesis_input += "Critique:\n" + "\n".join(f"- {c}" for c in v.critique) + "\n"
            synthesis_input += "Actionable Revisions:\n" + "\n".join(f"- {a}" for a in v.actionable_revisions) + "\n"

        chair_directive = call_llm(
            instructions=CHAIR_SYNTHESIZER_PROMPT,
            messages=[{"role": "user", "content": synthesis_input}],
            temperature=0.3,
        )

    log_event(
        "chair_synthesis",
        {
            "round": round_no,
            "module": module_title,
            "all_passed": all_passed,
            "avg_score": avg_score,
            "directive": chair_directive,
        },
    )

    return CouncilDecision(
        all_passed=all_passed,
        average_score=avg_score,
        verdicts=verdicts,
        synthesis_feedback=chair_directive,
    )

