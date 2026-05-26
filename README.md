# 🔬 Research Source Agent

An AI-powered research assistant that searches the web for information sources on any topic, then lets **you** decide which sources to keep — powered by LangChain, LangGraph, Tavily, and a Gradio UI.

---

## ✨ Features

- 🤖 **AI Agent** — uses `gpt-4o-mini` to reason and orchestrate tool calls
- 🌐 **Web Search** — powered by [Tavily](https://tavily.com/) for real-time, reliable results
- 🧠 **Memory & Checkpointing** — `MemorySaver` persists the graph state across the pause/resume cycle
- 🛑 **Human-in-the-Loop (HITL)** — the agent pauses after collecting sources and waits for user approval before continuing
- ✅ **Source Selection** — user selects which sources to keep; the agent filters and returns only the approved ones
- 🖥️ **Two interfaces** — a terminal CLI (`agent.py`) and a Gradio web UI (`app.py`)

---

## 🗂️ Project Structure

```
LangChain/
├── agent.py        # Core LangGraph agent — terminal (CLI) version
├── app.py          # Gradio web UI version
└── .env            # API keys (not committed to source control)
```

---

## ⚙️ Architecture

The agent is built as a **3-node LangGraph `StateGraph`**:

```
[START]
   │
   ▼
┌─────────┐     Tavily web search + GPT reasoning
│ search  │  ──────────────────────────────────────▶  numbered list of sources
└─────────┘
   │
   ▼
┌──────────────┐    interrupt() ← pauses here
│ human_review │  ──────────────────────────────────▶  user selects sources
└──────────────┘    Command(resume=...) ← resumes here
   │
   ▼
┌──────────┐     GPT filters to selected sources only
│ finalize │  ──────────────────────────────────────▶  final approved list
└──────────┘
   │
   ▼
 [END]
```

### State fields

| Field | Type | Description |
|---|---|---|
| `topic` | `str` | The research topic entered by the user |
| `sources` | `str` | Full numbered list of sources from the search agent |
| `selected_sources` | `str` | User's selection (e.g. `"1,3,5"` or `"all"`) |
| `final_answer` | `str` | The filtered, final list of approved sources |

### Human-in-the-Loop mechanism

1. After the `search` node completes, the graph reaches `human_review`
2. `interrupt(payload)` **pauses** the graph and returns control to the caller with the sources payload
3. The user reviews and provides their selection
4. `graph.invoke(Command(resume=user_input), config)` **resumes** the graph from where it paused
5. The same `thread_id` in the config ensures `MemorySaver` can restore the frozen state

---

## 🖥️ Interfaces

### 1. Terminal (CLI) — `agent.py`

A straightforward command-line interface. The agent prints the sources, prompts for input, then prints the final filtered list.

```bash
# Default topic
python agent.py

# Custom topic
python agent.py "quantum computing"
python agent.py "climate change solutions"
```

**Example session:**
```
Searching for sources on: "quantum computing"
────────────────────────────────────────────────────────────

📋 SOURCES FOUND:

1. IBM Quantum — https://quantum.ibm.com/
   Summary: Official IBM platform for quantum computing...

2. Nature: Quantum Information — https://www.nature.com/npjqi/
   Summary: Peer-reviewed journal covering quantum science...

...

────────────────────────────────────────────────────────────

Enter the numbers of the sources you want to keep (e.g. "1,3,5"), or type "all":
> 1,3

────────────────────────────────────────────────────────────
✅ Selected sources for topic: "quantum computing"

1. IBM Quantum — ...
3. Nature: Quantum Information — ...
```

---

### 2. Gradio Web UI — `app.py`

A browser-based chat interface with interactive source selection.

```bash
python app.py
# Opens at http://127.0.0.1:7860
```

**UI flow:**

| Step | What happens |
|---|---|
| 1 | User types a research topic and clicks **🔍 Search** |
| 2 | Agent searches the web — a loading message appears in the chat |
| 3 | Sources appear in the chat; a **CheckboxGroup** appears with all sources pre-checked |
| 4 | User deselects unwanted sources and clicks **✅ Confirm Selection** |
| 5 | Agent filters the list and displays the final approved sources in the chat |

---

## 🚀 Setup

### 1. Prerequisites

- Python 3.10+
- An [OpenAI API key](https://platform.openai.com/api-keys)
- A [Tavily API key](https://app.tavily.com/)

### 2. Install dependencies

```bash
pip install langchain langchain-openai langchain-tavily langgraph python-dotenv gradio
```

### 3. Configure API keys

Edit `.env` in the project root:

```env
OPENAI_API_KEY=sk-...
TAVILY_API_KEY=tvly-...
```

### 4. Run

```bash
# Terminal version
python agent.py "your topic here"

# Web UI
python app.py
```

---

## 📦 Key Dependencies

| Package | Version | Purpose |
|---|---|---|
| `langchain` | ≥0.3 | Agent orchestration (`create_agent`) |
| `langchain-openai` | latest | GPT-4o-mini model integration |
| `langchain-tavily` | latest | Tavily web search tool |
| `langgraph` | ≥1.0 | `StateGraph`, `interrupt`, `Command`, `MemorySaver` |
| `gradio` | ≥6.9 | Web UI with chat and checkboxes |
| `python-dotenv` | latest | Load API keys from `.env` |

---

## 🔑 Environment Variables

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI API key |
| `TAVILY_API_KEY` | Your Tavily search API key |
