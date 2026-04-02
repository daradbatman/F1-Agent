# F1 Agent — Local MVP

A multi-agent backend system for answering Formula 1 questions. Natural language queries arrive via a REST API, are routed by an orchestrator agent to specialist sub-agents, and responses are synthesised and returned to the caller.

## Architecture

```
Chat UI  ──POST /chat──►  FastAPI Gateway
                              │
                         ┌────▼────────┐
                         │ Orchestrator │  (LangGraph supervisor)
                         └──────┬──────┘
                    ┌───────────┴───────────┐
                    ▼                       ▼
           ┌────────────────┐    ┌──────────────────────┐
           │  F1 Data Agent │    │  Rules & Regs Agent  │
           │  (MCP client)  │    │   (RAG / ChromaDB)   │
           └────────┬───────┘    └──────────┬───────────┘
                    │                       │
           ┌────────▼────────┐     ┌────────▼────────┐
           │  f1-mcp-server  │     │   Wikipedia MD  │
           │   (FastF1)      │     │     files       │
           └────────┬────────┘     └─────────────────┘
                    │
          ┌─────────┴──────────┐
          ▼                    ▼
┌──────────────────┐  ┌────────────────────┐
│  F1 Live Timing  │  │   Jolpica API      │
│ (formula1.com)   │  │  (results/standings│
│ telemetry, laps  │  │   schedules)       │
└──────────────────┘  └────────────────────┘
```

## Prerequisites

- Python 3.11 or higher
- `uv` — fast Python package manager ([install guide](https://docs.astral.sh/uv/getting-started/installation/))
- Google AI Studio account (free, get your API key at [aistudio.google.com](https://aistudio.google.com))

---

## Quick Start

### 1. Set up the virtual environment

`uv` creates and manages a virtual environment automatically inside `.venv/` at the project root. Run this once after cloning:

```bash
# Install uv if you haven't already
curl -LsSf https://astral.sh/uv/install.sh | sh

# Clone the repo and enter the project directory
git clone <your-repo-url> f1-agent
cd f1-agent

# Create the virtual environment and install all dependencies
uv sync
```

**Activate the virtual environment** so you can run commands directly without the `uv run` prefix:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows (Command Prompt)
.venv\Scripts\activate.bat

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

Your prompt will change to show `(.venv)` when the environment is active. All `python` and `uvicorn` commands below assume the environment is activated. To deactivate at any time, run `deactivate`.

> **Tip:** If you prefer not to activate the environment, prefix every command with `uv run` instead — e.g. `uv run python -m scripts.fetch_wikipedia`. Both approaches are equivalent.

### 2. Configure environment

The F1 MCP server (powered by FastF1) is installed automatically as a Python dependency when you run `uv sync`. No additional setup is needed.

```bash
cp .env.example .env
# Edit .env and set your GOOGLE_API_KEY
```

### 3. Build the knowledge base

This is a two-step process. Run it once after setup, then re-run whenever you want to refresh the Wikipedia content.

**Step 1 — Fetch Wikipedia articles and convert to Markdown:**

```bash
python -m scripts.fetch_wikipedia
```

This fetches ~30 Formula 1 articles from Wikipedia, converts HTML to clean Markdown, and saves them to `data/wikipedia/`. Expect ~30 seconds (rate-limited at 0.5s per page to be respectful to MediaWiki).

**Step 2 — Chunk and embed into ChromaDB:**

```bash
python -m scripts.ingest_wikipedia
```

Reads all `.md` files, applies intelligent chunking (respects Markdown headers), embeds with `all-MiniLM-L6-v2` (~80 MB download on first run), and populates ChromaDB. Re-running wipes and rebuilds the collection cleanly to avoid duplicates.

### 4. Start the API server

```bash
uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
```

Visit `http://localhost:8000/docs` for interactive API documentation.

### 5. Test it

#### Option A: Using curl

```bash
# Health check
curl http://localhost:8000/health

# Data question (F1 Data Agent)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Who won the 2024 Monaco Grand Prix and what was the fastest lap?"}'

# Regulations question (RAG Agent)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "What happens if a driver exceeds the track limits three times?"}'

# Compound question (Both agents)
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Did Max Verstappen receive any penalties in 2024, and what regulation governs those penalties?"}'
```

#### Option B: Using the CLI (with streaming)

**Single query:**
```bash
python cli.py "Who won the 2024 F1 championship?"
```

**Interactive mode:**
```bash
python cli.py
# Then type your questions at the prompt
```

**Health check:**
```bash
python cli.py --health-check
```

**Non-streaming mode (full response at once):**
```bash
python cli.py "What is DRS?" --no-stream
```

**Custom API URL:**
```bash
python cli.py "Your question" --url http://example.com:8000
```

**CLI Help:**
```bash
python cli.py --help
```

---

## Project Structure

```
f1-agent/
├── pyproject.toml                 # Project metadata & dependencies
├── .env.example                   # Environment template
├── README.md                      # This file
├── cli.py                         # CLI tool for interactive queries (with streaming)
│
├── api/
│   ├── __init__.py
│   └── main.py                    # FastAPI gateway with /chat and /chat/stream endpoints
│
├── agents/
│   ├── __init__.py
│   ├── orchestrator.py            # LangGraph supervisor router
│   ├── f1_data_agent.py           # Sub-agent: live/historical F1 data (MCP)
│   └── rag_agent.py               # Sub-agent: rules & regulations (RAG)
│
├── mcp_client/
│   ├── __init__.py
│   └── client.py                  # Async MCP client wrapper with Pydantic schema generation
│
├── rag/
│   ├── __init__.py
│   ├── wiki_pages.py              # Curated Wikipedia article list
│   └── retriever.py               # ChromaDB RAG tool
│
├── scripts/
│   ├── __init__.py
│   ├── fetch_wikipedia.py         # Step 1: fetch & convert Wikipedia → Markdown
│   └── ingest_wikipedia.py        # Step 2: chunk & embed into ChromaDB
│
├── data/
│   └── wikipedia/                 # Auto-populated Markdown files (gitignored)
│       ├── formula_one_regulations.md
│       ├── formula_one_history.md
│       └── ...
│
└── chroma_db/                     # Auto-created ChromaDB persistence (gitignored)
```

---

## Tech Stack

| Concern | Choice | Rationale |
|---|---|---|
| Agent orchestration | **LangGraph** | Supervisor pattern for multi-agent routing |
| LLM | **Gemini 2.5 Flash** | Fast reasoning, large context, tool use; free tier via Google AI Studio |
| API gateway | **FastAPI** | Async, minimal boilerplate, auto docs |
| MCP client | **`mcp` Python SDK** | Official SDK; connects to any MCP server |
| F1 MCP server | **`f1-mcp-server`** (PyPI) | FastF1-backed Python MCP server; exposes race data as tools |
| RAG vector store | **ChromaDB** | Local, persistent, zero infrastructure |
| Embeddings | **`all-MiniLM-L6-v2`** | Runs offline, fast, 384-dim vectors |
| Wikipedia fetching | **`wikipedia-api`** | Clean MediaWiki API wrapper |
| HTML → Markdown | **`markdownify`** | Preserves structure; clean output |
| Package manager | **`uv`** | Fast; reproducible lockfile |

---

## Command-Line Interface (CLI)

The F1 Agent includes a powerful CLI tool (`cli.py`) for interactive querying with **real-time streaming responses**.

### Features

- **Streaming responses**: Watch the agent process your question in real-time via Server-Sent Events (SSE)
- **Interactive mode**: Chat-like interface for multiple queries without restarting
- **Health checks**: Verify API connectivity before querying
- **Multiple output modes**: Streaming or complete responses
- **Custom endpoints**: Point to any F1 Agent API instance

### Usage Examples

**Ask a single question (with streaming):**
```bash
python cli.py "Who won the 2024 F1 championship?"
```

**Interactive chat mode:**
```bash
python cli.py --interactive
# Type /quit to exit, /health to check API status, /help for commands
```

**Get the full response at once (no streaming):**
```bash
python cli.py "What is DRS?" --no-stream
```

**Check API health:**
```bash
python cli.py --health-check
```

**Connect to a remote API:**
```bash
python cli.py "Your question" --url http://example.com:8000
```

**Show all options:**
```bash
python cli.py --help
```

### Streaming Output Example

When running with streaming enabled, you'll see real-time updates:

```
Query: Who won the 2024 F1 championship?
--------------------------------------------------
[Processing...]
[Route: both]
[f1_data] Based on the 2024 season data...
[rag] According to F1 regulations...
Lewis Hamilton won the 2024 Abu Dhabi Grand Prix. According to F1 regulations, DRS can be used in designated zones...
--------------------------------------------------
```

---

## How It Works

1. **User sends a question** via `POST /chat` to the FastAPI gateway.

2. **Router node** classifies the question:
   - "data" → questions about race results, standings, lap times, schedules
   - "regulations" → rules, penalties, technical specs, car legality
   - "both" → compound questions needing both data and context

3. **F1 Data Agent** (if routed):
   - Invokes an async ReAct loop with MCP tools from the F1 MCP server
   - Calls tools like `get_driver_standings(season=2025)`, `get_race_results(...)`
   - The MCP server queries the Jolpica F1 API and returns results
   - Agent formats a natural language answer

4. **RAG Agent** (if routed):
   - Uses the `search_f1_knowledge` tool to query ChromaDB
   - Retrieves the top 5 most relevant Wikipedia excerpts
   - Agent synthesises them into a comprehensive answer

5. **Synthesiser node** combines partial answers into a single, coherent response.

6. **FastAPI returns** `{"reply": "...", "session_id": null}` to the caller.

---

## Configuration

Edit `.env` to customise:

```env
# Your Anthropic API key
ANTHROPIC_API_KEY=sk-ant-...

# ChromaDB storage path and collection name
CHROMA_PERSIST_DIR=./chroma_db
CHROMA_COLLECTION=f1_knowledge

# F1 MCP server command (how to spawn it)
F1_MCP_SERVER_CMD=mcp-server-f1

# API listening address and port
API_HOST=0.0.0.0
API_PORT=8000
```

---

## Adding New Wikipedia Topics

1. Edit `rag/wiki_pages.py` — add entries to the `WIKI_PAGES` list:

   ```python
   {"title": "Aerodynamics in motorsport", "category": "technical"},
   ```

2. Re-run the ingestion pipeline:

   ```bash
   python -m scripts.fetch_wikipedia
   python -m scripts.ingest_wikipedia
   ```

3. The knowledge base is now updated and ready to use.

---

## Limitations & Future Work

| Limitation | Fix | Status |
|---|---|---|
| No conversation memory | Add `ConversationBufferWindowMemory` with Redis/SQLite backing | Not started |
| Sub-agents run sequentially | Use LangGraph `Send` API for true parallel fan-out | Not started |
| ~~No streaming responses~~ | ~~Add FastAPI `StreamingResponse` + LangGraph streaming~~ | [DONE] CLI with streaming SSE |
| No observability | Integrate LangSmith tracing (`LANGCHAIN_TRACING_V2=true`) | Not started |
| Wikipedia content can go stale | Add APScheduler to auto-refresh weekly | Not started |
| Embeddings model downloaded on first run | Pre-cache via `scripts/download_models.py` | Not started |

---

## Troubleshooting

**Virtual environment not activating on Windows:**
- If PowerShell blocks the activation script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` first, then try again.
- Alternatively use `uv run <command>` to invoke any command without activating the environment.

**MCP server fails to connect:**
- Verify the f1-mcp-server package is installed: `python -m f1_mcp_server --help` (run from within the activated virtual environment)
- Check that `F1_MCP_SERVER_CMD` and `F1_MCP_SERVER_ARGS` in `.env` are set correctly (defaults are `python` and `-m f1_mcp_server`)
- Ensure all dependencies are installed: `uv sync`

**ChromaDB not found error:**
- Ensure you've run `python -m scripts.ingest_wikipedia` at least once
- Check that `CHROMA_PERSIST_DIR` in `.env` points to a valid directory

**Wikipedia fetch fails for a page:**
- Some Wikipedia articles may not exist or may have changed titles
- Edit `rag/wiki_pages.py` to remove or correct the title
- Re-run both fetch and ingest steps

**API returns 500 error:**
- Check the server logs for detailed error messages
- Verify `GOOGLE_API_KEY` is set correctly
- Ensure all dependencies are installed: `uv sync`

---

## References

- **f1-mcp-server (PyPI)**: https://pypi.org/project/f1-mcp-server/
- **FastF1 Library**: https://theoehrly.github.io/FastF1/
- **LangGraph Docs**: https://langchain-ai.github.io/langgraph/
- **MCP Specification**: https://spec.modelcontextprotocol.io/
- **ChromaDB Docs**: https://docs.trychroma.com/
- **uv Docs**: https://docs.astral.sh/uv/

## License

MIT
