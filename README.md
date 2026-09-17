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

## ⚡ Quick Run Reference

### 1. Commit Message Generator
```bash
python CommitMsgWriter/main.py
```

### 2. Vex Debate Agent
```bash
python vex/main.py
```

### 3. FastMCP Server & Client
```bash
# Terminal 1: Run server
python learn/fastmcpS.py

# Terminal 2: Run client
python learn/mcpclient.py
```

### 4. Local Ollama Agent
```bash
python learn/localollama.py
```

---

## 🔑 Required Environment Variables (`.env`)

```env
OPENROUTERKEY=...
ZLMKEY=...
```
