"""All settings in one place, read from environment variables or a .env file."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
if os.getenv("SHARED_ENV_FILE"):  # optional: several projects can use one key without copying it
    load_dotenv(ROOT / os.environ["SHARED_ENV_FILE"])


@dataclass(frozen=True)
class Settings:
    data_url: str = os.getenv("FUND_DATA_URL", "https://api.mfapi.in")
    # The second names are the ones the shared file uses.
    groq_api_key: str = os.getenv("GROQ_API_KEY") or os.getenv("Inkwell_Token", "")
    groq_model: str = os.getenv("GROQ_MODEL") or os.getenv("OPEN_AI_MODEL", "")
    max_tool_calls: int = 8  # stops an agent that keeps calling tools without finishing
    # Ask the user before every tool call (advanced/approval.py).
    ask_before_tools: bool = os.getenv("ASK_BEFORE_TOOLS", "").lower() == "true"

    @property
    def has_llm(self) -> bool:
        return bool(self.groq_api_key and self.groq_model)
