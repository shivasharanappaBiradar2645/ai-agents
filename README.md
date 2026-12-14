# AI Agents & Experiments

Personal workspace for testing AI agents, Model Context Protocol (MCP), LangGraph, multi-agent critique loops, local LLMs, and development tools.

---

## 📁 Project Structure

* **`azure-foundary/`** – Azure AI Foundry & Azure OpenAI agent experiments:
  * `llm_council/` – *The High LLM Council*: Multi-agent technical guide architect (`gpt-5.6-luna` / `gpt-4.1-mini` `--fast` mode) with curriculum planning, drafting, and multi-critic revision loops (`main.py`, `orchestrator.py`).
  * `scrapingbot/` – Autonomous lead-discovery agent combining Azure AI Foundry (`gpt-4.1-mini`), Apify, Exa, and Firecrawl (`main.py`, plus `main2.py` with persistent run-state memory and periodic context resets).
  * `taskagent/` – Terse CLI task manager using Azure AI Foundry Responses API function calling persisted to `tasks.json` (`task-agent.py`).
  * `writercritc/` – Iterative fiction writer/critic refinement loop (`gpt-6-astra`) scored against a strict JSON rubric (`main.py`).
* **`loom/`** – Narrative knowledge graph & cross-chapter continuity conflict detector powered by Groq (`openai/gpt-oss-120b`), **Kùzu** (`loom_kuzu.db`), and **PyVis** (`main.py`, `v1.py`).
* **`InboxTriager/`** – Local Gmail IMAP triage agent using Ollama (`qwen3.5.4bmy`) and Pydantic structured outputs to separate newsletters/promos from transactional mail (`main.py`).
* **`litert_memory_experiment/`** – LiteRT-LM (`gemma4-e2b`) memory, swap, and GPU benchmark harness across 4k/8k/16k contexts (`1.py`, `2.py`, `benchmark_summary.csv`).
* **`learnMemory/`** – 3-tier agent memory architecture with ChromaDB + WhatsApp persona cloning web app (`main.py`, `memory.py`, `.starfireraven/`).
* **`CommitMsgWriter/`** – CLI tool to generate conventional commit messages from staged git diffs via OpenRouter (`main.py`).
* **`vex/`** – Persona-driven debate agent powered by GLM-4.7-Flash with SQLite quote retrieval, emotion filters, and full-text search (`main.py`, `quotes.db`).
* **`learn/`** – Agent patterns, frameworks & study notes:
  * `fastmcpS.py` – FastMCP HTTP server exposing system tools.
  * `mcpclient.py` – Async MCP client for tool invocation.
  * `agnomcp.py` – Interactive Agno agent (`Groq` / `Ollama`) connected to a streamable-HTTP MCP server.
  * `localollama.py` – Local agent tool-calling loop using Ollama.
  * `toolcalliing.py` – OpenAI-compatible function calling loop with Zhipu GLM.
  * `learnlanggraph/` – LangGraph experiments: minimal `StateGraph` (`simplegraph.py`), ReAct tool-calling agent (`simpleagent.py`), and a stateful Telegram bot (`telegrambot.py`).
  * `learnProdRag/` – Production RAG architecture notes covering chunking, failure modes, hybrid BM25 + vector search, HNSW tuning, and observability (`NOTES`).
* **`voice_assistant.py`** – Real-time voice assistant combining Moonshine Voice (VAD, streaming STT, and Kokoro TTS) with Groq / Gemini.
* **`scrap.py` / `scrap2.py`** – Quick scratchpads for multi-turn ZAI chat and Ollama multimodal vision testing.
* **`REPO_CONTEXT.md`** – Maintained repository index for fast context loading when updating documentation.

---

## 🧪 Recent Experiments & Architectures

### 1. 🧠 3-Tier Agent Memory System (`learnMemory/`)
Explores solving context loss in local LLMs (`Gemma 4 e2B`) without blowing context limits:
- **Volatile Session Scratchpad**: Fast in-memory state.
- **Deterministic Auto-Extraction Pass**: Dedicated JSON-mode extraction pass running after user messages to guarantee memory persistence without relying on shaky model function calling.
- **Long-Term Vector Store**: ChromaDB semantic search retrieving relevant memories dynamically.
- **Message Compression**: Auto-summarizing conversation history as context reaches limits.

### 2. 💬 Persona Cloning & WhatsApp Chat Web App (`learnMemory/.starfireraven/`)
- **Chat Ingestion & Vector Search**: Parses 20,000+ WhatsApp chat lines into semantic vector chunks in ChromaDB.
- **Personality Modeling**: Multi-pass observational analysis to build a detailed `soul_shiva.md` persona profile (capturing vocabulary, emojis, emotional traits, and texting habits).
- **Web Interface**: Dark-mode WhatsApp web client + live secret spectator dashboard (`/admin`) to monitor persona interactions.
- **Model Comparison**: Benchmark comparisons between local small models (Gemma 4 e2B) and high-capacity cloud models (Groq `openai/gpt-oss-120b`).

### 3. 🕷️ Autonomous Web Scraping & Lead Discovery Agent (`azure-foundary/scrapingbot/`)
Autonomous multi-tool research agent targeting local IT & software companies in Goa, India:
- **Multi-Tool Pipeline**: Combines **Apify** (Google Maps places crawling), **Exa** (semantic search), **Firecrawl** (markdown extraction), and **Azure AI Foundry** (`gpt-4.1-mini`).
- **Cost & Guardrails**: Hard tool call budgets (`BUDGET`), circuit breaker on repeated non-discoveries (`STALE_LIMIT`), and rolling history trimming (`KEEP_FULL = 10`). `main2.py` adds persistent cross-run call memory and periodic context resets (`RESET_EVERY = 40`).
- **Validation**: Deduplicates by domain and verifies live HTTP status codes before saving to `companies.csv`.

### 4. 🕸️ Loom: Narrative Knowledge Graph & Conflict Detector (`loom/`)
Extracts characters, places, events, and evidence-verified relationships chapter-by-chapter using Groq (`openai/gpt-oss-120b`):
- **Graph Persistence**: Stores canonical entities, aliases, and relationships in an embedded **Kùzu** graph database (`loom_kuzu.db`).
- **Continuity Checking**: Compares each new chapter against prior chapters to flag continuity contradictions (`high`/`medium`/`low` severity) as structured JSON reports.
- **Visualization**: Exports an interactive **PyVis** network graph for exploring story entities and relationships.

### 5. 🏛️ The High LLM Council (`azure-foundary/llm_council/`)
Generates exhaustive multi-level technical guides (Basics → Intermediate → Advanced → Practice Labs) using an orchestrated writer + multi-critic loop:
- **Curriculum Blueprint**: Plans structured modules first, then drafts and revises each module up to `MAX_ROUNDS_PER_SECTION = 4` until every council critic scores >= 8/10.
- **Modes & Logging**: Supports deep mode (`gpt-5.6-luna`) and `--fast` mode (`gpt-4.1-mini`), logging full sessions to `council_transcript.jsonl`.

### 6. ⚡ LiteRT-LM Memory & Context Benchmark (`litert_memory_experiment/`)
Benchmarks `gemma4-e2b` across `4096`, `8192`, and `16384` context sizes (`2048` prefill / `512` decode tokens) while sampling Linux RAM/swap (`/proc/meminfo`, `/proc/vmstat`) and NVIDIA GPU memory (`nvidia-smi`):
- **4,096 ctx**: `3457.42 tok/s` prefill, `80.77 tok/s` decode, `1088 MB` peak GPU, `0 MB` swap.
- **8,192 ctx**: `3196.09 tok/s` prefill, `79.87 tok/s` decode, `1128 MB` peak GPU, `0 MB` swap.
- **16,384 ctx**: `2771.21 tok/s` prefill, `79.84 tok/s` decode, `1228 MB` peak GPU, `0 MB` swap.

---

## 📊 Experiment Findings & Benchmarks

| Metric / Feature | **Local Stack (Gemma 4 e2B / Ollama)** | **Cloud Stack (Groq - `openai/gpt-oss-120b`)** |
|---|---|---|
| **Privacy & Cost** | 100% Local, 0 Cloud dependency, Free | Requires API Key, Free tier TPM rate limits |
| **Tool-Calling Reliability** | Low on complex rules (resolved via dedicated code-level JSON extraction pass) | Extremely high, follows complex nested instructions cleanly |
| **Persona Mimicry Quality** | Requires short/condensed system prompt (~300 tokens) | Supports full detailed persona prompt (~2,500+ tokens) with past chat memories |
| **Context Window Handling** | 4,096 tokens (strictly budgeted) | Large context window (watch out for free tier 8,000 TPM rate limits) |

### 💡 Key Technical Takeaways
1. **Small Local Models (Gemma 4 e2B)**: Unreliable at deciding when to call memory tools dynamically during a multi-turn conversation. The solution is **code-level architecture**: running a dedicated, focused JSON-mode extraction pass after every user message to guarantee memory persistence.
2. **Cloud / Large Models (Groq `gpt-oss-120b`)**: Excel at rich persona mimicry and capturing subtle texting dynamics directly from detailed, un-condensed persona documents without missing nuance.
3. **LLM Scraping & Research Agents**: In our run, a single tool-calling agent (`gpt-4.1-mini` with Maps, Exa and Firecrawl tools) found ~12 companies in Goa before stopping, while manual search surfaced more. Likely causes: query diversification was left to the model instead of being enforced in code, candidates were trimmed from context before being saved, the model could end the run on its own, and a strict website-reachability check may have rejected valid companies. Next step is a deterministic query grid with LLM-based classification, plus logging of rejection reasons to measure where recall is lost.

---

## 😂 The AI Persona Prank
Hosted the WhatsApp web app and let friends log in to chat, thinking they were talking to me... except it was the Groq persona AI responding in my style! 

**Result**: Got caught **very early**! They immediately called out *"this is not u shiva"* because the model was being slightly too polite instead of my usual chaotic college self. 10/10 fun experiment.

---

## 🔑 Required Environment Variables (`.env`)

```env
# LLM Providers
OPENROUTERKEY=...
GEMINIKEY=...
ZLMKEY=...
GROQKEYy=...

# Azure AI Foundry / Azure OpenAI
FOUNDARY_PROJECT_ENDPOINT=...
FOUNDARY_API_KEY=...

# Scraping & Search
APIFY_KEY=...
EXA_KEY=...
FIRECRAWL_KEY=...

# Telegram Bot (learn/learnlanggraph/telegrambot.py)
TELEGRAM_TOKEN=...
ALLOWED_USER_ID=...
```
