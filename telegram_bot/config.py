"""Configuration from environment."""
import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (parent of telegram_bot)
_root = Path(__file__).resolve().parent.parent
load_dotenv(_root / ".env")

TELEGRAM_API_TOKEN = os.getenv("TELEGRAM_API_TOKEN", "").strip()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:8000").strip()


def validate():
    """Raise ValueError if required config is missing."""
    if not TELEGRAM_API_TOKEN:
        raise ValueError("TELEGRAM_API_TOKEN не задан в .env")
    if not OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY не задан в .env")
