"""Application configuration, loaded once from environment / .env file."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
CHAT_MODEL = os.getenv("CHAT_MODEL", "gpt-4o-mini")
EMBED_MODEL = os.getenv("EMBED_MODEL", "text-embedding-3-small")
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'servicedesk.db'}")

DATA_DIR = BASE_DIR / "data"

# Hard limits around agent autonomy
MAX_AGENT_MOVES = 8
RETRIEVAL_TOP_K = 3
DUPLICATE_THRESHOLD = 0.80
LOW_CONFIDENCE_THRESHOLD = 0.5
# Below this cosine similarity a match is noise, not a match - suppress it
SIMILARITY_FLOOR = 0.35


def ai_available() -> bool:
    return bool(OPENAI_API_KEY)
