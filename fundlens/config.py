"""All settings in one place, read from environment variables or a .env file."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    data_url: str = os.getenv("FUND_DATA_URL", "https://api.mfapi.in")
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    groq_model: str = os.getenv("GROQ_MODEL", "")
    max_tool_calls: int = 8  # stops an agent that keeps calling tools without finishing
    # Task 2 (advanced/approval.py): ask the user before every tool call.
    ask_before_tools: bool = os.getenv("ASK_BEFORE_TOOLS", "").lower() == "true"

    @property
    def has_llm(self) -> bool:
        return bool(self.groq_api_key and self.groq_model)
