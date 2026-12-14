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
# Shared with the Cloudflare Worker (wrangler secret PROXY_SECRET). Only requests carrying it may set the
# visitor's IP and country via X-Client-IP / X-Client-Country. Empty = never trust those headers.
PROXY_SECRET = os.getenv("PROXY_SECRET", "").strip()
RATE_LIMIT_PER_HOUR = int(os.getenv("RATE_LIMIT_PER_HOUR", "10"))
DB_PATH = os.getenv("DB_PATH", str(BASE_DIR / "nivaya.db"))  # local-dev fallback only

# Supabase. When SUPABASE_URL + SUPABASE_SERVICE_KEY are set, all persistence goes to Supabase
# Postgres; otherwise a local SQLite file (DB_PATH) is used for development.
SUPABASE_URL = (os.getenv("SUPABASE_URL") or "").rstrip("/")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY") or ""
# Only needed for older projects that still sign user JWTs with the legacy HS256 secret.
SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET") or ""


def supabase_configured():
    return bool(SUPABASE_URL and SUPABASE_SERVICE_KEY)
FAKE_LLM = os.getenv("FAKE_LLM", "0") == "1"

# ISSN ownership checks against DOAJ and OpenAlex (risk signals). Results are cached for 7 days here.
ISSN_LOOKUPS = os.getenv("ISSN_LOOKUPS", "1") == "1"
# Institution search and lookups go to the ROR API (api.ror.org). Tests turn this off.
ROR_LOOKUPS = os.getenv("ROR_LOOKUPS", "1") == "1"
ISSN_CACHE_PATH = os.getenv("ISSN_CACHE_PATH", str(BASE_DIR / ".cache" / "issn_cache.json"))

FIELDS = ["CS", "ECE", "EEE", "IT", "Mech", "Civil", "Other"]
BUDGETS = {"free": 0, "5k": 5000, "any": None}
TIMELINES = [1, 3, 6]
IDEA_MIN, IDEA_MAX = 50, 1500
