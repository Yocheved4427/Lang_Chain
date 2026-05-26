# 🔬 Research Source Agent

An AI-powered research assistant that searches the web for information sources on any topic, then lets **you** decide which sources to keep — powered by LangChain, LangGraph, Tavily, and a Gradio UI.

---

## ✨ Features

- 🤖 **AI Agent** — uses `gpt-4o-mini` with `parallel_tool_calls=False` to safely orchestrate tool calls
- 🌐 **Web Search** — powered by [Tavily](https://tavily.com/) for real-time, reliable results
- 🧠 **Memory & Checkpointing** — `MemorySaver` persists graph state across the pause/resume cycle
- 🛑 **Human-in-the-Loop (HITL)** — the agent pauses after collecting sources; you approve or reject before anything continues
- ✅ **Approve & Filter** — select specific sources; the agent returns only what you approved
- 🔄 **Reject & Re-search** — provide feedback and the agent performs a new, improved search
- 🔑 **Key validation** — startup fails with a clear message if API keys are missing or not set
- 🖥️ **Two interfaces** — terminal CLI (`agent.py`) and Gradio web UI (`app.py`)
- 🗂️ **Modular architecture** — logic is split across `config/`, `agents/`, `tools/`, `services/`, and `ui/`

---

## 🗂️ Project Structure

```
LangChain/
├── config/
│   └── settings.py           # Loads .env, validates required API keys at startup
├── agents/
│   └── research_agent.py     # create_agent + system prompt + parallel_tool_calls=False
├── tools/
│   └── search_tool.py        # Tavily search tool initialization
├── services/
│   ├── graph_service.py      # StateGraph: search → human_review → finalize (+ reject loop)
│   ├── approval_service.py   # Source parsing, checkbox label building, approve/reject helpers
│   └── chat_service.py       # start_run / resume_run — bridges UI ↔ graph
├── ui/
│   ├── components.py         # All Gradio components declared as module-level objects
│   └── handlers.py           # handle_search, handle_approve, handle_reject generators
├── agent.py                  # CLI entry point
├── app.py                    # Gradio web UI entry point
├── .env                      # API keys (not committed — see .gitignore)
├── .gitignore
└── README.md
```

---

## ⚙️ Architecture

The agent is a **3-node LangGraph `StateGraph`** with a reject-and-re-search loop:

```
[START]
   │
   ▼
┌─────────┐     Tavily web search + GPT reasoning
│ search  │  ──────────────────────────────────────▶  numbered list of sources
└─────────┘  ◀──────────────────── (re-search with feedback)
   │                                                  │
   ▼                                                  │  reject
┌──────────────┐   interrupt() pauses here            │
│ human_review │  ────────────────────────────────────┘
└──────────────┘   Command(resume=...) resumes here
   │  approve
   ▼
┌──────────┐     GPT filters down to selected sources only
│ finalize │  ──────────────────────────────────────▶  final approved list
└──────────┘
   │
   ▼
 [END]
```

### State fields

| Field | Type | Description |
|---|---|---|
| `topic` | `str` | Research topic entered by the user |
| `sources` | `str` | Numbered list of sources produced by the search agent |
| `feedback` | `str` | Rejection message — fed back into `search` for a refined re-search |
| `selected_sources` | `str` | Approval selection: comma-separated numbers or `"all"` |
| `final_answer` | `str` | Final filtered and formatted list of approved sources |

### Human-in-the-Loop mechanism

1. After `search` completes, the graph enters `human_review`
2. `interrupt(payload)` **pauses** the graph and returns the sources to the caller
3. The user either **approves** (with an optional source selection) or **rejects** (with feedback text)
4. `graph.invoke(Command(resume=payload), config)` **resumes** the graph
5. On **approve** → `finalize` filters and returns results
6. On **reject** → the graph routes back to `search` with the feedback, which the agent uses to improve its query
7. The `thread_id` in the config allows `MemorySaver` to restore the frozen state across multiple `invoke()` calls

### Why `parallel_tool_calls=False`?

Without this flag, the LLM could call the search tool and try to approve results in the same step, bypassing the HITL interrupt entirely. Setting it to `False` ensures each tool call happens in its own step so the graph can pause at the right moment.

---

## 🖥️ Interfaces

### 1. Terminal CLI — `agent.py`

```bash
# Default topic
python agent.py

# Custom topic
python agent.py "quantum computing"
```

**Example session:**
```
Searching for sources on: "quantum computing"
------------------------------------------------------------
 SOURCES FOUND:

1. IBM Quantum — https://quantum.ibm.com/
   Summary: Official IBM platform for quantum computing...

2. Nature: Quantum Information — https://www.nature.com/npjqi/
   Summary: Peer-reviewed journal covering quantum science...

------------------------------------------------------------
Options:
  [1] Approve selected sources
  [2] Reject and re-search with feedback

Choose (1/2): 1

Enter source numbers to keep (e.g. 1,3,5) or press Enter for all: 1,3

------------------------------------------------------------
✅ Selected sources for topic: "quantum computing"

1. IBM Quantum — ...
3. Nature: Quantum Information — ...
```

---

### 2. Gradio Web UI — `app.py`

```bash
python app.py
# Opens at http://127.0.0.1:7860
```

**UI flow:**

| Step | What happens |
|---|---|
| 1 | User types a research topic and clicks **🔍 Search** |
| 2 | Agent searches the web; chat shows a loading message |
| 3 | Sources appear in the chat; all sources are pre-checked in a **CheckboxGroup** |
| 4a — Approve | Uncheck unwanted sources → click **✅ Approve Selected** → final list displayed |
| 4b — Reject | Type feedback → click **🔄 Reject & Re-search** → agent searches again → back to step 3 |

---

## 🚀 Setup

### 1. Prerequisites

- Python 3.10 – 3.13 *(Python 3.14 has Pydantic v1 incompatibilities)*
- An [OpenAI API key](https://platform.openai.com/api-keys)
- A [Tavily API key](https://app.tavily.com/)

### 2. Install dependencies

```bash
pip install langchain langchain-openai langchain-tavily langgraph python-dotenv gradio
```

### 3. Configure API keys

Fill in `.env` in the project root:

```env
OPENAI_API_KEY=sk-...
TAVILY_API_KEY=tvly-...

# Optional overrides
OPENAI_MODEL=gpt-4o-mini
TAVILY_MAX_RESULTS=5
```

### 4. Run

```bash
# Web UI (recommended)
python app.py

# Terminal CLI
python agent.py "your topic here"
```

---

## 📦 Key Dependencies

| Package | Purpose |
|---|---|
| `langchain` | Agent orchestration (`create_agent`) |
| `langchain-openai` | GPT-4o-mini model integration |
| `langchain-tavily` | Tavily web search tool |
| `langgraph` | `StateGraph`, `interrupt`, `Command`, `MemorySaver` |
| `gradio` ≥6.9 | Web UI — chat, checkboxes, buttons |
| `python-dotenv` | Load API keys from `.env` |

---

## 🔑 Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `OPENAI_API_KEY` | ✅ | — | OpenAI API key |
| `TAVILY_API_KEY` | ✅ | — | Tavily search API key |
| `OPENAI_MODEL` | ✗ | `gpt-4o-mini` | OpenAI model to use |
| `TAVILY_MAX_RESULTS` | ✗ | `5` | Max search results per query |

