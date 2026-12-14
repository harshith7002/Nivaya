import os
import sys
from pathlib import Path

# app.py builds the app at import time (for gunicorn), before any fixture runs. Turn off the
# DOAJ/OpenAlex background lookups here, before config is first imported, so tests never reach them.
os.environ["ISSN_LOOKUPS"] = "0"
os.environ["ROR_LOOKUPS"] = "0"

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402


@pytest.fixture(autouse=True)
def no_real_supabase(monkeypatch):
    """Never let tests reach a real Supabase project, even if backend/.env has keys."""
    monkeypatch.setattr(config, "SUPABASE_URL", "")
    monkeypatch.setattr(config, "SUPABASE_SERVICE_KEY", "")
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", "")


@pytest.fixture(autouse=True)
def no_real_issn_lookups(monkeypatch):
    """create_app() would start DOAJ/OpenAlex lookups in a background thread; tests use fakes instead."""
    monkeypatch.setattr(config, "ISSN_LOOKUPS", False)
