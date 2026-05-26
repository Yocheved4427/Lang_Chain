import os
import re
import time
from dotenv import load_dotenv
from typing import Optional
from typing_extensions import TypedDict

import gradio as gr

from langchain_openai import ChatOpenAI
from langchain_tavily import TavilySearch
from langchain_core.messages import HumanMessage, SystemMessage
from langchain.agents import create_agent
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt, Command

load_dotenv()

# ── Tools ─────────────────────────────────────────────────────────────────────
tavily_tool = TavilySearch(
    max_results=5,
    tavily_api_key=os.getenv("TAVILY_API_KEY"),
)

# ── Model ─────────────────────────────────────────────────────────────────────
model = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0,
    api_key=os.getenv("OPENAI_API_KEY"),
)

# ── System prompt ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = SystemMessage(content=(
    "You are a research assistant specialized in collecting and summarizing "
    "information sources on any given topic.\n\n"
    "Your responsibilities:\n"
    "1. Search for reliable and relevant sources about the requested topic using "
    "the available search tools.\n"
    "2. Gather a diverse set of sources: news articles, academic references, "
    "official websites, and expert opinions.\n"
    "3. Present results as a NUMBERED LIST. For each source provide: title, URL, "
    "a brief summary, and its relevance to the topic.\n"
    "4. Organize the results clearly, grouping sources by sub-topic when possible.\n"
    "5. Always cite your sources and avoid presenting unverified information as fact.\n\n"
    "Your goal is to give the user a comprehensive numbered list of sources "
    "so they can review and decide which ones to keep."
))

# ── Sub-agent ─────────────────────────────────────────────────────────────────
search_agent = create_agent(
    model=model,
    tools=[tavily_tool],
    system_prompt=SYSTEM_PROMPT,
)

# ── LangGraph state ───────────────────────────────────────────────────────────
class AgentState(TypedDict):
    topic: str
    sources: Optional[str]
    selected_sources: Optional[str]
    final_answer: Optional[str]

def search_node(state: AgentState) -> dict:
    result = search_agent.invoke({
        "messages": [HumanMessage(
            content=f"Collect and present as a numbered list the information "
                    f"sources on the following topic: {state['topic']}"
        )]
    })
    return {"sources": result["messages"][-1].content}

def human_review_node(state: AgentState) -> dict:
    user_decision = interrupt({
        "sources": state["sources"],
    })
    return {"selected_sources": user_decision}

def finalize_node(state: AgentState) -> dict:
    selection = (state["selected_sources"] or "").strip().lower()
    if selection == "all":
        final_answer = (
            f"✅ **All sources approved** for topic: *{state['topic']}*\n\n"
            + state["sources"]
        )
    else:
        filter_prompt = (
            f"The user reviewed the following numbered list of sources:\n\n"
            f"{state['sources']}\n\n"
            f"The user chose to keep only these entries: {state['selected_sources']}.\n\n"
            "Please output ONLY the selected sources, preserving their original "
            "formatting and numbering."
        )
        filtered = model.invoke([HumanMessage(content=filter_prompt)])
        final_answer = (
            f"✅ **Selected sources** for topic: *{state['topic']}*\n\n"
            + filtered.content
        )
    return {"final_answer": final_answer}

# ── Graph ─────────────────────────────────────────────────────────────────────
checkpointer = MemorySaver()

graph = (
    StateGraph(AgentState)
    .add_node("search", search_node)
    .add_node("human_review", human_review_node)
    .add_node("finalize", finalize_node)
    .add_edge(START, "search")
    .add_edge("search", "human_review")
    .add_edge("human_review", "finalize")
    .add_edge("finalize", END)
    .compile(checkpointer=checkpointer)
)

# ── Parse numbered sources from agent text ────────────────────────────────────
def parse_sources(text: str) -> list[str]:
    """Extract individual numbered source blocks from the agent's output."""
    # Split on lines that start a new numbered item (1. / 2. etc.)
    parts = re.split(r"\n(?=\d+\.)", text.strip())
    sources = [p.strip() for p in parts if p.strip()]
    return sources

# ── Gradio state helpers ──────────────────────────────────────────────────────
# We store per-session state in gr.State:
#   thread_id   – LangGraph config thread
#   raw_sources – full text from agent
#   parsed      – list of individual source strings
#   stage       – "idle" | "searching" | "review" | "done"

def start_search(topic: str, session: dict, history: list):
    if not topic.strip():
        yield history, session, gr.update(), gr.update(visible=False), gr.update(visible=False)
        return

    thread_id = f"thread_{int(time.time())}"
    session = {"thread_id": thread_id, "raw_sources": "", "parsed": [], "stage": "searching"}

    history = history + [
        (f"🔍 Research topic: **{topic}**", None),
        (None, "⏳ Searching for sources, please wait…"),
    ]
    yield history, session, gr.update(value="", interactive=False), gr.update(visible=False), gr.update(visible=False)

    config = {"configurable": {"thread_id": thread_id}}
    first_run = graph.invoke({"topic": topic}, config)
    interrupts = first_run.get("__interrupt__", [])

    if interrupts:
        raw = interrupts[0].value["sources"]
        parsed = parse_sources(raw)
        session["raw_sources"] = raw
        session["parsed"] = parsed
        session["stage"] = "review"

        history = history[:-1] + [
            (None, "📋 Here are the sources I found. **Select the ones you want to keep** and click *Confirm Selection*:")
        ]

        choices = [f"Source {i+1}: {src[:120].splitlines()[0]}…" for i, src in enumerate(parsed)]

        yield (history, session,
               gr.update(interactive=False),
               gr.update(choices=choices, value=choices, visible=True),
               gr.update(visible=True))
    else:
        history = history[:-1] + [
            (None, first_run.get("final_answer") or first_run.get("sources", ""))
        ]
        session["stage"] = "done"
        yield history, session, gr.update(interactive=True), gr.update(visible=False), gr.update(visible=False)


def confirm_selection(chosen: list, session: dict, history: list):
    if session.get("stage") != "review":
        yield history, session, gr.update(visible=True), gr.update(visible=True)
        return

    config = {"configurable": {"thread_id": session["thread_id"]}}

    if not chosen:
        selection_text = "all"
        display = "all sources"
    else:
        indices = []
        for label in chosen:
            m = re.match(r"Source (\d+)", label)
            if m:
                indices.append(int(m.group(1)))
        selection_text = ", ".join(str(i) for i in sorted(indices))
        display = f"sources: {selection_text}"

    history = history + [
        (f"✅ I selected {display}", None),
        (None, "⏳ Preparing your final list…"),
    ]
    yield history, session, gr.update(visible=False), gr.update(visible=False)

    second_run = graph.invoke(Command(resume=selection_text), config)
    final = second_run.get("final_answer", "")
    session["stage"] = "done"

    history = history[:-1] + [(None, final)]
    yield history, session, gr.update(visible=False), gr.update(visible=False)


# ── UI layout ─────────────────────────────────────────────────────────────────
with gr.Blocks(title="Research Agent") as demo:
    gr.Markdown("# 🔬 Research Source Agent\nEnter a topic and the agent will find sources for you. You then choose which ones to keep.")

    session_state = gr.State({})

    chatbot = gr.Chatbot(label="Conversation", height=480)

    with gr.Row():
        topic_input = gr.Textbox(
            placeholder="e.g. Artificial Intelligence in healthcare",
            label="Research Topic",
            scale=5,
        )
        search_btn = gr.Button("🔍 Search", variant="primary", scale=1)

    source_checkboxes = gr.CheckboxGroup(
        label="📋 Select sources to keep",
        visible=False,
        interactive=True,
    )

    confirm_btn = gr.Button("✅ Confirm Selection", variant="primary", visible=False)

    # Wire up search
    search_btn.click(
        fn=start_search,
        inputs=[topic_input, session_state, chatbot],
        outputs=[chatbot, session_state, topic_input, source_checkboxes, confirm_btn],
    )
    topic_input.submit(
        fn=start_search,
        inputs=[topic_input, session_state, chatbot],
        outputs=[chatbot, session_state, topic_input, source_checkboxes, confirm_btn],
    )

    # Wire up HITL confirmation
    confirm_btn.click(
        fn=confirm_selection,
        inputs=[source_checkboxes, session_state, chatbot],
        outputs=[chatbot, session_state, source_checkboxes, confirm_btn],
    )

if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft())
