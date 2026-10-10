import ollama
import json
import os
import atexit
import logging
from pathlib import Path

import requests
from memory import Memory


MODEL = "gemmamy:latest"   


MAX_MSG_CHARS = 9000   
KEEP_LAST_N   = 4      


logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
    filename="app.log",
    filemode="w"
)

mem    = Memory(dbpath="./memory")
client = ollama.Client()




_EXTRACT_PROMPT = """\
Extract ALL key facts about the user from the message below. Output ONLY valid JSON.

Rules:
- Extract everything personal: names, location, occupation, year of study, \
  goals, project names, topics they want to learn, preferences, deadlines, tools they use.
- Extract MULTIPLE facts if the message contains them — do not skip any.
- Do NOT extract questions, requests, or general knowledge statements.
- Keys: short snake_case strings. Values: short strings.
- If nothing personal to extract, output exactly: {}

Examples:
  User: "my name is Shiva"
  → {"user_name": "Shiva"}

  User: "i m shiva, final year student in india, working on placement"
  → {"user_name": "Shiva", "student_year": "final year", "location": "India", "current_focus": "placement"}

  User: "i want to learn advanced python and design patterns for my project"
  → {"learning_goal": "advanced Python and design patterns", "reason": "final year project"}

  User: "what is 2+2?"
  → {}
"""


def extract_and_save_facts(user_msg: str) -> None:
    """
    Dedicated extraction pass: runs a focused JSON-mode LLM call to pull
    facts from the user's message, then saves them to both scratchpad and
    long-term memory automatically.
    """
    try:
        resp = client.chat(
            model=MODEL,
            messages=[
                {"role": "system", "content": _EXTRACT_PROMPT},
                {"role": "user",   "content": user_msg},
            ],
            stream=False,
            format="json",   
        )
        raw = resp.message.content.strip()
        facts: dict = json.loads(raw)

        for key, value in facts.items():
            if key and value:
                mem.update_scratchpad(str(key), str(value))
                mem.save_long_term(str(key), str(value))
                logging.info(f"[auto-extract] {key} = {value}")

    except json.JSONDecodeError:
        logging.warning(f"[auto-extract] JSON parse failed: {raw!r}")
    except Exception as e:
        logging.warning(f"[auto-extract] Failed: {e}")



def build_system_prompt(latest_user_msg: str = "") -> str:
    """
    Assemble the system prompt in three layers:
      1. soul.md           — base persona & rules
      2. Long-term memory  — top-3 ChromaDB hits for the latest user message
      3. Scratchpad        — current session key-value notes
    """
    base = Path("soul.md").read_text(encoding="utf-8")

    if latest_user_msg:
        lt_hits = mem.search_long_term(latest_user_msg, n_results=3)
        lt_section = "\n".join(f"- {m}" for m in lt_hits) if lt_hits else "(empty)"
    else:
        lt_section = "(empty)"

    pad_section = json.dumps(mem.scratchpad, indent=2) if mem.scratchpad else "(empty)"

    return (
        f"{base}\n\n---\n\n"
        f"## Long-term Memory (retrieved)\n{lt_section}\n\n"
        f"## Current Scratchpad\n{pad_section}\n"
    )



def compress_messages(messages: list) -> list:
    """
    When message history grows beyond MAX_MSG_CHARS, summarise the older
    portion and save the summary to long-term memory.
    The most recent KEEP_LAST_N messages are always kept verbatim.
    """
    chat_msgs   = messages[1:]         
    total_chars = sum(len(str(m.get("content", ""))) for m in chat_msgs)

    if total_chars <= MAX_MSG_CHARS:
        return messages

    logging.info(f"Compressing message queue ({total_chars} chars > {MAX_MSG_CHARS})")

    to_summarise = chat_msgs[:-KEEP_LAST_N]
    to_keep      = chat_msgs[-KEEP_LAST_N:]

    if not to_summarise:
        return messages

    transcript = "\n".join(
        f"{m['role'].upper()}: {m.get('content', '')}"
        for m in to_summarise
        if m.get("content")
    )

    summary_resp = client.chat(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "Summarise this conversation into 3-5 bullet points. "
                    "Keep only: key facts, decisions, and important context. Be brief."
                )
            },
            {"role": "user", "content": transcript},
        ],
        stream=False,
    )
    summary = summary_resp.message.content
    logging.info(f"Compression summary: {summary[:120]}...")

    mem.save_long_term("conversation_summary", summary)

    return [
        messages[0],    
        {
            "role":    "assistant",
            "content": f"[Earlier conversation — summarised]\n{summary}",
        },
        *to_keep,
    ]



def list_files(path: str = "."):
    """List the files in a directory. Use '.' for the current directory."""
    return os.listdir(path)


def get_quote(anime: str = ""):
    """Fetch a random quote from an anime show."""
    response = requests.get(
        "https://yurippe.vercel.app/api/quotes",
        params={"show": anime, "random": 1},
    )
    return response.json()


def get_item_scratchpad(key: str = ""):
    """Return the value of a key from the scratchpad."""
    return mem.get_scratchpad(key)


def set_item_scratchpad(key: str = "", value: str = ""):
    """Set or update a value in the scratchpad (session memory)."""
    if not key or not value:
        return "No key or value provided."
    mem.update_scratchpad(key, value)
    return f"Saved '{key}' to scratchpad."


def save_to_long_term(key: str = "", value: str = ""):
    """Permanently save a fact to long-term memory (persists across sessions)."""
    if not key or not value:
        return "No key or value provided."
    mem.save_long_term(key, value)
    return f"Saved '{key}' to long-term memory."


def search_long_term(query: str = ""):
    """Search long-term memory for facts relevant to a query."""
    if not query:
        return "No query provided."
    results = mem.search_long_term(query)
    return results if results else "No relevant memories found."


tool_directory = {
    "list_files":          list_files,
    "get_quote":           get_quote,
    "get_item_scratchpad": get_item_scratchpad,
    "set_item_scratchpad": set_item_scratchpad,
    "save_to_long_term":   save_to_long_term,
    "search_long_term":    search_long_term,
}



def on_exit():
    """Auto-sync the scratchpad to ChromaDB when the session ends."""
    if mem.scratchpad:
        logging.info("Session ending — syncing scratchpad to long-term memory...")
        mem.sync_scratchpad_to_long_term()
        logging.info("Sync complete.")

atexit.register(on_exit)



messages: list = []

user_data = input("> ")

extract_and_save_facts(user_data)

messages.append({"role": "system", "content": build_system_prompt(user_data)})
messages.append({"role": "user",   "content": user_data})

while True:
    latest_user = next(
        (m["content"] for m in reversed(messages) if m["role"] == "user"), ""
    )
    messages[0]["content"] = build_system_prompt(latest_user)

    messages = compress_messages(messages)

    response = client.chat(
        model=MODEL,
        messages=messages,
        stream=False,
        tools=[tool_directory[k] for k in tool_directory],
        think=False,
    )

    if response.message.tool_calls:
        messages.append(response.message)
        for call in response.message.tool_calls:
            logging.info(f"Tool: {call.function.name}  args: {call.function.arguments}")
            result = tool_directory[call.function.name](**(call.function.arguments or {}))
            messages.append({
                "role":      "tool",
                "tool_name": call.function.name,
                "content":   json.dumps(result),
            })
        continue

    messages.append({
        "role":    "assistant",
        "content": response.message.content,
    })

    print(f"assistant: {response.message.content}")
    user_data = input("> ")

    extract_and_save_facts(user_data)
    messages.append({"role": "user", "content": user_data})
