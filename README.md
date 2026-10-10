# AI Agents & Experiments

Personal workspace for testing AI agents, Model Context Protocol (MCP), local LLMs, and development tools.

---

## 📁 Project Structure

* **`CommitMsgWriter/`** – CLI tool to generate conventional commit messages from staged git diffs via OpenRouter (`main.py`).
* **`vex/`** – Persona-driven debate agent powered by GLM-4.7-Flash with SQLite quote retrieval, emotion filters, and full-text search (`main.py`, `quotes.db`).
* **`learn/`** – Agent patterns & experiments:
  * `fastmcpS.py` – FastMCP HTTP server exposing system tools.
  * `mcpclient.py` – Async MCP client for tool invocation.
  * `localollama.py` – Local agent tool-calling loop using Ollama.
  * `toolcalliing.py` – OpenAI-compatible function calling loop with Zhipu GLM.
  * `learnProdRag/NOTES` – Production RAG architecture notes (chunking, hybrid search, HNSW, observability).
* **`scrap.py` / `scrap2.py`** – Quick scratchpads for multi-turn ZAI chat and Ollama multimodal vision testing.

---

## 🧪 Recent Experiments & Memory Architecture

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

---

## 😂 The AI Persona Prank
Hosted the WhatsApp web app and let friends log in to chat, thinking they were talking to me... except it was the Groq persona AI responding in my style! 

**Result**: Got caught **very early**! They immediately called out *"this is not u shiva"* because the model was being slightly too polite instead of my usual chaotic college self. 10/10 fun experiment.

---

## 🔑 Required Environment Variables (`.env`)

```env
OPENROUTERKEY=...
ZLMKEY=...
GROQKEYy=...
```
