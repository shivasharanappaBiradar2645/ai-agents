
import json
import os
import re
import time

from openai import AzureOpenAI
from dotenv import load_dotenv

load_dotenv()

client = AzureOpenAI(
    api_key=os.environ["FOUNDARY_API_KEY"],
    azure_endpoint="https://learning-foundary-resource.openai.azure.com",
    api_version="2025-04-01-preview",
)



MODEL = "gpt-6-astra"
MAX_ROUNDS = 4
LOG_FILE = "transcript.jsonl"

WRITER_SYSTEM = """You are a fiction writer. Write the scene the user asks for.
When given critic feedback, revise the previous draft to fix EVERY listed issue.
Keep what already works. Output only the scene text, no commentary."""

CRITIC_SYSTEM = """You are a strict fiction editor. Judge the draft against the rubric.
Be specific and concrete. Quote the exact line that has the problem.
Do not praise filler. Do not be nice for the sake of it.

Rubric (score each 1-10):
- show_dont_tell: emotion shown through action/detail, not stated
- dialogue: sounds like real people, distinct voices
- pacing: no dead weight, scene has a clear turn
- specificity: concrete details, no generic phrases

Respond with ONLY JSON:
{"scores": {"show_dont_tell": int, "dialogue": int, "pacing": int, "specificity": int},
 "issues": ["specific problem 1", "specific problem 2"],
 "pass": true/false}
Set pass=true only if every score >= 8."""


def log(agent: str, round_no: int, content: str) -> None:
    with open(LOG_FILE, "a") as f:
        f.write(json.dumps({"t": time.time(), "round": round_no, "agent": agent, "content": content}) + "\n")


def call_llm(system: str, messages: list[dict], temperature: float = 0.7) -> str:
    resp = client.responses.create(
        model=MODEL,
        instructions=system,
        input=messages,
    )
    return resp.output_text.strip()


def parse_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"no JSON in critic output: {text[:200]}")
    return json.loads(match.group(0))


def run(task: str) -> str:
    writer_history = [{"role": "user", "content": task}]
    draft = ""
    best_draft, best_score = "", -1

    for round_no in range(1, MAX_ROUNDS + 1):
        draft = call_llm(WRITER_SYSTEM, writer_history, temperature=0.8)
        writer_history.append({"role": "assistant", "content": draft})
        log("writer", round_no, draft)

        critic_input = f"Task given to writer:\n{task}\n\nDraft:\n{draft}"
        raw = call_llm(CRITIC_SYSTEM, [{"role": "user", "content": critic_input}], temperature=0.2)
        log("critic", round_no, raw)
        try:
            review = parse_json(raw)
        except (ValueError, json.JSONDecodeError) as e:
            print(f"[round {round_no}] critic output unparseable: {e}")
            continue

        total = sum(review["scores"].values())
        print(f"[round {round_no}] scores={review['scores']} total={total} pass={review['pass']}")

        if total > best_score:
            best_draft, best_score = draft, total
        if review["pass"]:
            print("critic passed it.")
            return draft

        feedback = "Critic feedback:\n" + "\n".join(f"- {i}" for i in review["issues"])
        writer_history.append({"role": "user", "content": feedback + "\n\nRevise the scene."})

    print(f"hit MAX_ROUNDS, returning best draft (score {best_score})")
    return best_draft


if __name__ == "__main__":
    task="l"
    print("\n=== FINAL ===\n")
    print(run(task))