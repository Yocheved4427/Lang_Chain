"""
tools/search_tool.py
────────────────────
Initializes the Tavily web-search tool used by the research agent.
"""

from langchain_tavily import TavilySearch
from config.settings import TAVILY_API_KEY, TAVILY_MAX_RESULTS

tavily_tool = TavilySearch(
    max_results=TAVILY_MAX_RESULTS,
    tavily_api_key=TAVILY_API_KEY,
)
