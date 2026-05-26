import os
import sys
import time
from dotenv import load_dotenv
from typing import TypedDict, Optional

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

tools = [tavily_tool]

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

# ── Sub-agent (search + react) ────────────────────────────────────────────────
search_agent = create_agent(
    model=model,
    tools=tools,
    system_prompt=SYSTEM_PROMPT,
)

# ── State ─────────────────────────────────────────────────────────────────────
class AgentState(TypedDict):
    topic: str
    sources: Optional[str]
    selected_sources: Optional[str]
    final_answer: Optional[str]

# ── Node 1 — Search ───────────────────────────────────────────────────────────
def search_node(state: AgentState) -> dict:
    print(f"\nSearching for sources on: \"{state['topic']}\"\n" + "─" * 60)

    result = search_agent.invoke({
        "messages": [
            HumanMessage(
                content=(
                    f"Collect and present as a numbered list the information "
                    f"sources on the following topic: {state['topic']}"
                )
            )
        ]
    })

    last_message = result["messages"][-1]
    return {"sources": last_message.content}

# ── Node 2 — Human-in-the-Loop (interrupt) ────────────────────────────────────
def human_review_node(state: AgentState) -> dict:
    """
    interrupt() pauses the graph here and surfaces the payload to the caller.
    Execution resumes only when the caller provides Command(resume=value).
    """
    user_decision = interrupt({
        "sources": state["sources"],
        "prompt": (
            'Enter the numbers of the sources you want to keep '
            '(e.g. "1,3,5"), or type "all" to keep everything:'
        ),
    })

    return {"selected_sources": user_decision}

# ── Node 3 — Finalize ─────────────────────────────────────────────────────────
def finalize_node(state: AgentState) -> dict:
    selection = (state["selected_sources"] or "").strip().lower()

    if selection == "all":
        final_answer = (
            f"✅ All sources approved for topic: \"{state['topic']}\"\n\n"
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
            f"✅ Selected sources for topic: \"{state['topic']}\"\n\n"
            + filtered.content
        )

    return {"final_answer": final_answer}

# ── Graph with MemorySaver checkpointer ───────────────────────────────────────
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

# ── Main runner ───────────────────────────────────────────────────────────────
def run_with_hitl(topic: str):
    # Unique thread_id so the checkpointer can store/restore state per run
    config = {"configurable": {"thread_id": f"thread_{int(time.time())}"}}

    # ── Phase 1: run until the Human-in-the-Loop interrupt ──────────────────
    first_run = graph.invoke({"topic": topic}, config)

    # The interrupt payload is surfaced under the __interrupt__ key
    interrupts = first_run.get("__interrupt__", [])

    if interrupts:
        payload = interrupts[0].value
        print("\n📋 SOURCES FOUND:\n")
        print(payload["sources"])
        print("\n" + "─" * 60)

        user_input = input(f"\n{payload['prompt']}\n> ").strip()

        # ── Phase 2: resume the graph with the user's decision ───────────────
        second_run = graph.invoke(Command(resume=user_input), config)

        print("\n" + "─" * 60)
        print(second_run.get("final_answer", ""))
    else:
        # Graph ran to completion without pausing (fallback)
        print(first_run.get("final_answer") or first_run.get("sources", ""))


if __name__ == "__main__":
    topic = sys.argv[1] if len(sys.argv) > 1 else "Artificial Intelligence in healthcare"
    run_with_hitl(topic)