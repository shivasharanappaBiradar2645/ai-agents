import json
import logging
import re
import time
from typing import Any, Dict, List, Optional
from openai import AzureOpenAI
import config
from config import (
    FOUNDARY_API_KEY,
    AZURE_ENDPOINT,
    API_VERSION,
    TRANSCRIPT_FILE,
)

logger = logging.getLogger("llm_council")

if not FOUNDARY_API_KEY:
    raise ValueError("FOUNDARY_API_KEY is not set in the environment or .env file.")

client = AzureOpenAI(
    api_key=FOUNDARY_API_KEY,
    azure_endpoint=AZURE_ENDPOINT,
    api_version=API_VERSION,
    timeout=600.0,
)


def log_event(event_type: str, details: Dict[str, Any]) -> None:
    """Appends an event log entry to the JSONL transcript file."""
    record = {
        "timestamp": time.time(),
        "event_type": event_type,
        **details,
    }
    with open(TRANSCRIPT_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def call_llm(
    instructions: str,
    messages: List[Dict[str, str]],
    temperature: Optional[float] = None,
    model: Optional[str] = None,
) -> str:
    """
    Calls the Azure OpenAI responses API.
    Falls back to config.FALLBACK_MODEL if primary model encounters an unexpected error.
    """
    selected_model = model or getattr(config, "DEFAULT_MODEL", "gpt-6-astra")
    fallback_model = getattr(config, "FALLBACK_MODEL", "gpt-4.1-mini")

    try:
        resp = client.responses.create(
            model=selected_model,
            instructions=instructions,
            input=messages,
        )
        return resp.output_text.strip()
    except Exception as primary_err:
        logger.warning(
            f"Call failed with model '{selected_model}': {primary_err}. Trying fallback '{fallback_model}'..."
        )
        if selected_model == fallback_model:
            raise primary_err
        try:
            resp = client.responses.create(
                model=fallback_model,
                instructions=instructions,
                input=messages,
            )
            return resp.output_text.strip()
        except Exception as fallback_err:
            logger.error(f"Fallback model also failed: {fallback_err}")
            raise fallback_err


def extract_json(raw_text: str) -> Dict[str, Any]:
    """
    Robustly extracts and parses a JSON object from text that may contain
    markdown code fences, conversational comments, or whitespace.
    """
    cleaned = raw_text.strip()
    # Strip markdown fences if present
    if "```json" in cleaned:
        cleaned = re.sub(r"^```json\s*", "", cleaned, flags=re.MULTILINE)
    if "```" in cleaned:
        cleaned = re.sub(r"^```\s*", "", cleaned, flags=re.MULTILINE)

    # Search for the outermost JSON object
    match = re.search(r"(\{.*\})", cleaned, re.DOTALL)
    if match:
        target = match.group(1).strip()
        return json.loads(target)

    # Fallback: direct loads
    return json.loads(cleaned)
