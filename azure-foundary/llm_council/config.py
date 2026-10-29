import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Base directories
BASE_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = BASE_DIR / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
TRANSCRIPT_FILE = BASE_DIR / "council_transcript.jsonl"

# Azure OpenAI configurations
FOUNDARY_API_KEY = os.getenv("FOUNDARY_API_KEY", "")
AZURE_ENDPOINT = os.getenv(
    "AZURE_OPENAI_ENDPOINT",
    "https://learning-foundary-resource.openai.azure.com"
)
API_VERSION = os.getenv("AZURE_OPENAI_API_VERSION", "2025-04-01-preview")

# Model settings
DEFAULT_MODEL = os.getenv("COUNCIL_MODEL", "gpt-5.6-luna")
FALLBACK_MODEL = "gpt-4.1-mini"

# Council thresholds
MIN_PASSING_SCORE = 8  # Each council member must give at least 8/10
MAX_ROUNDS_PER_SECTION = 4  # Maximum critique & revision iterations per section
WRITER_TEMPERATURE = 0.7
COUNCIL_TEMPERATURE = 0.2
