# Repository Context Map (`ai-agents`)

> **Purpose:** Reference index for AI assistants updating `README.md` without re-reading the entire repository.
> **Last Synced:** 2026-12-14 (Git HEAD: `9a02b28` — `feat: add MCP integration and LiteRT-LM memory benchmark scripts`)

---

## How to Use This File in Future Sessions
1. Read this file (`REPO_CONTEXT.md`), `README.md`, and `.gitignore`.
2. Respect `.gitignore`: do **not** add gitignored private/local folders or files (e.g. `dume/`, `.internship/`, `logs/`, `emails.json`, `done_calls.json`, etc.) to `README.md` unless already intentionally featured there.
3. Check only what changed since the last sync:
   ```bash
   git status -s
   git log --oneline 9a02b28..HEAD
   git diff --name-only 9a02b28..HEAD
   ```
3. Inspect only newly added or modified files, update `REPO_CONTEXT.md`, and then update `README.md`.

---

## Top-Level Structure & Projects

### 1. `azure-foundary/` — Azure OpenAI & AI Foundry Agents
- **`azure-foundary/llm_council/`** — *The High LLM Council*: Multi-agent technical guide generator (Basics → Intermediate → Advanced → Practice Labs) using a writer + multi-critic revision loop.
  - `main.py`: CLI (`--topic`, `--rounds`, `--output`, `--fast`). Uses `rich` for terminal UI.
  - `config.py`: Azure OpenAI endpoint config, `DEFAULT_MODEL` (`gpt-5.6-luna` via `COUNCIL_MODEL`, fallback `gpt-4.1-mini`), `MIN_PASSING_SCORE = 8`, `MAX_ROUNDS_PER_SECTION = 4`.
  - `orchestrator.py`: `CouncilOrchestrator` — designs curriculum blueprint, drafts modules, runs council critique/revision loop, outputs Markdown to `output/` and logs to `council_transcript.jsonl`.
  - `council.py`, `writer.py`, `llm.py`: Council evaluation, drafting/revision prompts, and Azure OpenAI client wrapper.
- **`azure-foundary/scrapingbot/`** — Autonomous lead-discovery & web-scraping agent targeting local IT/software companies in Goa, India (moved here from root `scraping_bots.py`).
  - `main.py`: Uses Azure AI Foundry (`AIProjectClient`, `gpt-4.1-mini`), Apify (`compass/crawler-google-places`), Exa (`exa_py`), and Firecrawl. Includes `BUDGET` caps, `STALE_LIMIT = 10`, `KEEP_FULL = 10`, domain deduplication, HTTP reachability check, and saves to `companies.csv` + `logs/`.
  - `main2.py`: Extended/long-running version (`MAX_STEPS = 2000`, `STALE_LIMIT = 40`, `RESET_EVERY = 40` context rebuild from CSV + `done_calls.json` persistent memory across runs).
- **`azure-foundary/taskagent/`** — Terse CLI task manager backed by JSON.
  - `task-agent.py`: Uses Azure AI Foundry (`gpt-4.1-mini`) Responses API with function calling (`add_task`, `list_tasks`, `complete_task`) persisted to `tasks.json`.
- **`azure-foundary/writercritc/`** — Fiction writer/critic iterative refinement loop.
  - `main.py`: Uses `AzureOpenAI` (`gpt-6-astra` Responses API) with a 4-round writer/strict-critic JSON rubric (`show_dont_tell`, `dialogue`, `pacing`, `specificity`; pass if all >= 8) and logs to `transcript.jsonl`.

### 2. `loom/` — Narrative Knowledge Graph & Continuity Conflict Detector
- **`loom/main.py`**: Extracts entities (`Person`, `Place`, `Event`, `Concept`, `Organization`, `Object`) and evidence-verified relationships from story chapters using Groq (`openai/gpt-oss-120b` via OpenAI-compatible client, `GROQKEYy`).
  - Stores chapter graphs in **Kùzu** (`loom_kuzu.db`), resolves aliases/canonical names, detects continuity conflicts against prior chapters (`ConflictAnalysis` with `high`/`medium`/`low` severity), writes `output/conflicts_chapter_<N>.json`, and exports an interactive **PyVis** graph to `output/graph.html`.
  - CLI: `python main.py <chapter_file> [chapter_number]` (supports single chapter or auto-splitting `story.txt` / `chapter1.txt`–`chapter3.txt`).
- **`loom/v1.py`**: Earlier prototype using NetworkX + PyVis without Kùzu persistence or cross-chapter conflict detection.

### 3. `InboxTriager/` — Local Email Triage Agent
- **`InboxTriager/main.py`**: Connects to Gmail (`[Gmail]/Spam` via `imap_tools`) using credentials from `emails.json` and classifies unseen emails with a local Ollama model (`qwen3.5.4bmy`) into Pydantic-validated JSON (`delete: bool`, `summary: str`). Distinguishes promotional/newsletter mail from transactional/actionable mail (deletion line currently commented out for safety).

### 4. `litert_memory_experiment/` — LiteRT-LM Memory & GPU Benchmark
- **`litert_memory_experiment/1.py`**: Benchmarks `gemma4-e2b` across context sizes (`4096`, `8192`, `16384`) with `PREFILL_TOKENS = 2048` and `DECODE_TOKENS = 512`, sampling `/proc/meminfo`, `/proc/vmstat` (swap), and `nvidia-smi` GPU memory/utilization. Outputs `resource_metrics.csv` and `benchmark_summary.csv`.
  - Observed summary (`benchmark_summary.csv`): ~3457→2771 tok/s prefill, ~80 tok/s decode, ~1088–1228 MB peak GPU memory, 0 MB swap across 4k–16k contexts.
- **`litert_memory_experiment/2.py`**: Live `psutil` process monitor printing CPU %, RSS, and VMS for `litert-lm` and `python` processes.

### 5. `learn/` — Agent Patterns, MCP, LangGraph & RAG Notes
- **`learn/fastmcpS.py`**: FastMCP HTTP server exposing system tools.
- **`learn/mcpclient.py`**: Async MCP client for tool invocation.
- **`learn/agnomcp.py`**: Interactive CLI agent using **Agno** (`Groq` `openai/gpt-oss-120b` / `Ollama`) connected to a streamable-HTTP MCP server (`http://127.0.0.1:2785/mcp`).
- **`learn/localollama.py`**: Local agent tool-calling loop using Ollama.
- **`learn/toolcalliing.py`**: OpenAI-compatible function calling loop with Zhipu GLM.
- **`learn/learnlanggraph/`**:
  - `simplegraph.py`: Minimal 2-node `StateGraph` (`shout` → `exclaim`).
  - `simpleagent.py`: ReAct-style tool-calling `StateGraph` with `ChatOllama` (`gemmamy`) and `ToolNode`.
  - `telegrambot.py`: Telegram bot (`python-telegram-bot`) backed by a LangGraph `StateGraph` + `InMemorySaver` checkpointer and `ALLOWED_USER_ID` access filter.
- **`learn/learnProdRag/`**: Production RAG study notes (`NOTES` covering chunking strategies, 5 failure modes, hybrid BM25 + vector search, HNSW `M`/`ef`, observability) and placeholder `main.py`.

### 6. `learnMemory/` — 3-Tier Memory & Persona Cloning
- `main.py`, `memory.py`, `soul.md`, `memory/` (ChromaDB): 3-tier memory system for local LLMs (`Gemma 4 e2B`) combining volatile scratchpad, deterministic JSON-mode auto-extraction pass, ChromaDB long-term vector store, and message compression.
- `learnMemory/.starfireraven/`: WhatsApp chat ingestion (`ingest.py` for 20k+ lines into ChromaDB), multi-pass personality modeling (`build_soul.py` → `soul_shiva.md`), and dark-mode WhatsApp web app + `/admin` spectator dashboard (`app.py` local, `app_groq.py` Groq `openai/gpt-oss-120b`).

### 7. Root Scripts & Other Projects
- **`CommitMsgWriter/main.py`**: CLI tool generating conventional commit messages from staged git diffs via OpenRouter.
- **`vex/main.py` & `vex/quotes.db`**: Persona-driven debate agent powered by GLM-4.7-Flash with SQLite quote retrieval, emotion filters, and full-text search.
- **`voice_assistant.py`**: Real-time voice assistant combining Moonshine Voice (VAD, streaming STT, Kokoro TTS) with Groq / Gemini.
- **`scrap.py` / `scrap2.py`**: Quick scratchpads for multi-turn ZAI chat and Ollama multimodal vision testing.
- **`requirements.txt`**: Base dependencies (`requests`, `python-dotenv`, `fastmcp`, `ollama`, `zai-sdk`).

---

## Environment Variables (`.env` keys — never store values here)
- **LLM APIs**: `OPENROUTERKEY`, `GEMINIKEY`, `ZLMKEY`, `GROQKEYy`, `NVIDIAKey`, `HFTOKEN`, `FASTINO_API_KEY`
- **Azure AI Foundry**: `FOUNDARY_PROJECT_ENDPOINT`, `FOUNDARY_API_KEY`, `FOUNDARY_OPENAI`
- **Scraping & Search**: `EXA_KEY`, `APIFY_KEY`, `FIRECRAWL_KEY`
- **Databases / Memory**: `QDRANTURLy`, `QDRANTKEYy`, `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`, `AURA_INSTANCEID`, `AURA_INSTANCENAME`, `COGNEE_API_KEY`, `COGNEE_ENDPOINT`
- **Integrations**: `TELEGRAM_TOKEN`, `ALLOWED_USER_ID`

---

## `README.md` Style & Editorial Notes
- Keep the clean section structure with emoji headings (`📁 Project Structure`, `🧪 Recent Experiments & Memory Architecture`, `📊 Experiment Findings & Benchmarks`, `🔑 Required Environment Variables`).
- Preserve the user's **Experiment Findings & Benchmarks**, **Key Technical Takeaways**, and **😂 The AI Persona Prank** sections—update/append rather than deleting personal context.
