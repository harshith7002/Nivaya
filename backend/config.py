import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"

DEFAULT_ORIGINS = [
    "https://nivaya.xyz",
    "https://www.nivaya.xyz",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]


def _split(value):
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def groq_keys():
    keys = _split(os.getenv("GROQ_API_KEYS"))
    single = (os.getenv("GROQ_API_KEY") or "").strip()
    if single and single not in keys:
        keys.append(single)
    return keys


GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GROQ_EXTRACT_MODEL = os.getenv("GROQ_EXTRACT_MODEL", "openai/gpt-oss-20b")
GROQ_OUTLINE_MODEL = os.getenv("GROQ_OUTLINE_MODEL", GROQ_MODEL)
ALLOWED_ORIGINS = DEFAULT_ORIGINS + _split(os.getenv("ALLOWED_ORIGINS"))
RATE_LIMIT_PER_HOUR = int(os.getenv("RATE_LIMIT_PER_HOUR", "10"))
DB_PATH = os.getenv("DB_PATH", str(BASE_DIR / "nivaya.db"))
FAKE_LLM = os.getenv("FAKE_LLM", "0") == "1"

FIELDS = ["CS", "ECE", "EEE", "IT", "Mech", "Civil", "Other"]
BUDGETS = {"free": 0, "5k": 5000, "any": None}
TIMELINES = [1, 3, 6]
IDEA_MIN, IDEA_MAX = 50, 1500
