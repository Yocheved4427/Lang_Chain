"""
config/settings.py
──────────────────
Loads environment variables and validates that required API keys are present.
Raises a clear error at startup if anything is missing.
"""

import os
from dotenv import load_dotenv

load_dotenv()


def _require(key: str) -> str:
    value = os.getenv(key)
    if not value or value.startswith("your_"):
        raise EnvironmentError(
            f"Missing or placeholder value for environment variable: {key}\n"
            f"Please set it in your .env file."
        )
    return value


# Validated keys — will raise EnvironmentError on startup if missing
OPENAI_API_KEY: str = _require("OPENAI_API_KEY")
TAVILY_API_KEY: str = _require("TAVILY_API_KEY")

# Model configuration
OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
TAVILY_MAX_RESULTS: int = int(os.getenv("TAVILY_MAX_RESULTS", "5"))
