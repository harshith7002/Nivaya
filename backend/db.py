"""Persistence. Supabase Postgres (via its REST API, service key) in production,
SQLite for local development when Supabase isn't configured.

Both stores expose the same methods:
  add_waitlist(email) -> bool           True if added, False if already present
  ensure_profile(user) -> dict          create the profile row on first sign-in, return it
"""
import logging
import os
import sqlite3
from datetime import datetime, timezone

import requests

import config

log = logging.getLogger("nivaya.db")

PROFILE_FIELDS = [
    "id", "email", "username", "full_name", "avatar_url", "college", "branch", "grad_year",
    "linkedin_url", "github_url", "is_private", "hide_college", "hide_rejected", "is_admin", "created_at",
]


class StoreError(Exception):
    pass


def _profile_seed(user):
    meta = user.get("user_metadata") or {}
    return {
        "id": user["sub"],
        "email": (user.get("email") or "").lower(),
        "full_name": (meta.get("full_name") or meta.get("name") or "")[:100] or None,
        "avatar_url": meta.get("avatar_url") or meta.get("picture"),
    }


class SupabaseStore:
    kind = "supabase"

    def __init__(self, url, key, session=None, timeout=10):
        self.rest = f"{url}/rest/v1"
        self.key = key
        self.http = session or requests.Session()
        self.timeout = timeout

    def _headers(self, prefer=None):
        h = {"apikey": self.key, "Content-Type": "application/json"}
        # Legacy service_role keys are JWTs and go in Authorization too; new sb_secret_ keys must not.
        if self.key.startswith("eyJ"):
            h["Authorization"] = f"Bearer {self.key}"
        if prefer:
            h["Prefer"] = prefer
        return h

    def _call(self, method, path, **kw):
        try:
            resp = self.http.request(method, f"{self.rest}/{path}", timeout=self.timeout, **kw)
        except requests.RequestException as exc:
            raise StoreError(f"Supabase unreachable: {exc.__class__.__name__}") from exc
        return resp

    def add_waitlist(self, email, source="landing"):
        resp = self._call("POST", "waitlist", json={"email": email, "source": source},
                          headers=self._headers("return=minimal"))
        if resp.status_code in (200, 201, 204):
            return True
        if resp.status_code == 409:  # unique violation
            return False
        raise StoreError(f"waitlist insert failed: HTTP {resp.status_code}")

    def ensure_profile(self, user):
        resp = self._call("POST", "profiles?on_conflict=id", json=_profile_seed(user),
                          headers=self._headers("resolution=ignore-duplicates,return=minimal"))
        if resp.status_code not in (200, 201, 204):
            raise StoreError(f"profile upsert failed: HTTP {resp.status_code}")
        resp = self._call("GET", f"profiles?id=eq.{user['sub']}&select={','.join(PROFILE_FIELDS)}",
                          headers=self._headers())
        if resp.status_code != 200 or not resp.json():
            raise StoreError(f"profile read failed: HTTP {resp.status_code}")
        return resp.json()[0]


class SqliteStore:
    """Local development only. Mirrors the Supabase tables this phase uses."""

    kind = "sqlite"

    def __init__(self, path):
        self.path = path

    def _connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute(
            "CREATE TABLE IF NOT EXISTS waitlist (id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " email TEXT NOT NULL UNIQUE, source TEXT NOT NULL DEFAULT 'landing', created_at TEXT NOT NULL)"
        )
        cols = {r[1] for r in conn.execute("PRAGMA table_info(waitlist)")}
        if "source" not in cols:  # file created by the v1 schema
            conn.execute("ALTER TABLE waitlist ADD COLUMN source TEXT NOT NULL DEFAULT 'landing'")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, email TEXT NOT NULL, username TEXT UNIQUE,"
            " full_name TEXT, avatar_url TEXT, college TEXT, branch TEXT, grad_year INTEGER, linkedin_url TEXT,"
            " github_url TEXT, is_private INTEGER NOT NULL DEFAULT 0, hide_college INTEGER NOT NULL DEFAULT 0,"
            " hide_rejected INTEGER NOT NULL DEFAULT 0, is_admin INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)"
        )
        return conn

    def add_waitlist(self, email, source="landing"):
        conn = self._connect()
        try:
            with conn:
                conn.execute("INSERT INTO waitlist (email, source, created_at) VALUES (?, ?, ?)",
                             (email, source, datetime.now(timezone.utc).isoformat()))
            return True
        except sqlite3.IntegrityError:
            return False
        finally:
            conn.close()

    def list_waitlist(self):
        conn = self._connect()
        try:
            return [dict(r) for r in conn.execute("SELECT email, source, created_at FROM waitlist ORDER BY id")]
        finally:
            conn.close()

    def ensure_profile(self, user):
        seed = _profile_seed(user)
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "INSERT OR IGNORE INTO profiles (id, email, full_name, avatar_url, created_at) VALUES (?, ?, ?, ?, ?)",
                    (seed["id"], seed["email"], seed["full_name"], seed["avatar_url"],
                     datetime.now(timezone.utc).isoformat()),
                )
            row = dict(conn.execute("SELECT * FROM profiles WHERE id = ?", (seed["id"],)).fetchone())
        finally:
            conn.close()
        for k in ("is_private", "hide_college", "hide_rejected", "is_admin"):
            row[k] = bool(row[k])
        return {k: row.get(k) for k in PROFILE_FIELDS}


def make_store():
    if config.supabase_configured():
        return SupabaseStore(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
    if os.getenv("RENDER") == "true":
        log.error("SUPABASE_URL/SUPABASE_SERVICE_KEY not set on Render: falling back to ephemeral SQLite")
    return SqliteStore(config.DB_PATH)
