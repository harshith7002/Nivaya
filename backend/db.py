"""Persistence. Supabase Postgres (via its REST API, service key) in production,
SQLite for local development when Supabase isn't configured.

Both stores expose the same methods:
  add_waitlist(email) -> bool           True if added, False if already present
  ensure_profile(user) -> dict          create the profile row on first sign-in, return it
  add_report(row) -> dict               raises DuplicateError for a 2nd report (same venue/year)
  reports_for_venues(ids) -> [dict]     visible reports for those venue ids (stats only)
  admin_list_reports(limit) -> [dict]   newest first, including hidden, with reporter email
  set_report_hidden(id, hidden) -> dict|None
  add_usage_event(row)                  one anonymous /api/analyze event (migration 0005)
  usage_stats(since) -> dict            searches/signups/reports per UTC day and top countries since a datetime
  get_profile_by_username(name) -> dict|None
  update_profile(user_id, fields) -> dict   raises DuplicateError if the username is taken
  list_papers(user_id) -> [dict]        newest year first
  add_paper(row) -> dict                raises DuplicateError for the same DOI twice
  delete_paper(user_id, id) -> bool     only the owner's paper
  feed(filters, limit, offset) -> [dict]  accepted papers from public profiles, by year then newest added, each with
                                          a "student" dict (username, full_name, avatar_url, college,
                                          branch, hide_college). Filters: college (name), college_ror_id,
                                          country, branch, venue_id, year, terms (title words), verified_only.

Institution columns (college_ror_id, college_country) come from migration 0004. Until it has been run,
SupabaseStore notices the missing columns and works without them (country/ROR filters match nothing).
"""
FEED_PAPER_FIELDS = ["id", "title", "venue_id", "venue_other", "year", "doi", "link", "verification", "created_at"]
FEED_STUDENT_FIELDS = ["username", "full_name", "avatar_url", "college", "college_ror_id", "college_country",
                       "branch", "hide_college", "is_private"]
INSTITUTION_COLS = ("college_ror_id", "college_country")
import logging
import os
import sqlite3
import time
from datetime import datetime, timezone

import requests

import config

log = logging.getLogger("nivaya.db")

PROFILE_FIELDS = [
    "id", "email", "username", "full_name", "avatar_url", "college", "college_ror_id", "college_country",
    "branch", "grad_year",
    "linkedin_url", "github_url", "is_private", "hide_college", "hide_rejected", "is_admin", "created_at",
]


REPORT_FIELDS = [
    "id", "user_id", "venue_id", "venue_other", "year", "outcome", "review_weeks", "fee_inr", "college",
    "college_ror_id", "college_country", "doi", "link", "verified", "verification", "comment", "hidden", "created_at",
]
PAPER_FIELDS = ["id", "user_id", "title", "venue_id", "venue_other", "year", "outcome", "doi", "link",
                "verified", "verification", "created_at"]
STATS_FIELDS = ["venue_id", "outcome", "review_weeks", "fee_inr", "college", "verified", "verification"]


class StoreError(Exception):
    pass


class DuplicateError(StoreError):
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
        if resp.status_code == 400 and self._cols_present and self._mentions_institution_cols(resp):
            # Migration 0004 hasn't been run yet: work without the new columns and retry once.
            log.warning("college_ror_id/college_country missing: run supabase/migrations/0004_institutions.sql")
            self._cols_present, self._cols_missing_since = False, time.monotonic()
            return self._call(method, self._strip_path(path), **self._strip_kw(kw))
        return resp

    # ------------------------------------------------------------ migration 0004 compatibility
    _cols_present = True
    _cols_missing_since = 0.0

    @staticmethod
    def _mentions_institution_cols(resp):
        try:
            text = resp.text or ""
        except Exception:  # noqa: BLE001 - test doubles may not have .text
            return False
        return any(c in text for c in INSTITUTION_COLS)

    def has_institution_cols(self):
        """False after a request failed for lack of migration 0004; tried again after 5 minutes."""
        if not self._cols_present and time.monotonic() - self._cols_missing_since > 300:
            self._cols_present = True
        return self._cols_present

    @staticmethod
    def _strip(select):
        return ",".join(c for c in select.split(",") if c not in INSTITUTION_COLS)

    def _strip_path(self, path):
        if "select=" not in path:
            return path
        base, _, query = path.partition("?")
        parts = [f"select={self._strip(p[7:])}" if p.startswith("select=") else p for p in query.split("&")]
        return base + "?" + "&".join(parts)

    def _strip_kw(self, kw):
        kw = dict(kw)
        if isinstance(kw.get("params"), dict):
            params = {k: v for k, v in kw["params"].items() if not any(c in k for c in INSTITUTION_COLS)}
            if "select" in params:
                params["select"] = self._strip(params["select"])
            kw["params"] = params
        if isinstance(kw.get("json"), dict):
            kw["json"] = {k: v for k, v in kw["json"].items() if k not in INSTITUTION_COLS}
        return kw

    def _fields(self, fields):
        select = ",".join(fields)
        return select if self.has_institution_cols() else self._strip(select)

    def _compat_row(self, row):
        if self.has_institution_cols():
            return row
        return {k: v for k, v in row.items() if k not in INSTITUTION_COLS}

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
        resp = self._call("GET", f"profiles?id=eq.{user['sub']}&select={self._fields(PROFILE_FIELDS)}",
                          headers=self._headers())
        if resp.status_code != 200 or not resp.json():
            raise StoreError(f"profile read failed: HTTP {resp.status_code}")
        return resp.json()[0]

    # ------------------------------------------------------------ profiles & papers
    def get_profile_by_username(self, username):
        params = {"username": f"eq.{username}", "select": self._fields(PROFILE_FIELDS)}
        resp = self._call("GET", "profiles", params=params, headers=self._headers())
        if resp.status_code != 200:
            raise StoreError(f"profile lookup failed: HTTP {resp.status_code}")
        rows = resp.json()
        return rows[0] if rows else None

    def update_profile(self, user_id, fields):
        params = {"id": f"eq.{user_id}", "select": self._fields(PROFILE_FIELDS)}
        resp = self._call("PATCH", "profiles", params=params, json=self._compat_row(fields),
                          headers=self._headers("return=representation"))
        if resp.status_code == 409:
            raise DuplicateError("username taken")
        if resp.status_code != 200 or not resp.json():
            raise StoreError(f"profile update failed: HTTP {resp.status_code}")
        return resp.json()[0]

    def list_papers(self, user_id):
        params = {"user_id": f"eq.{user_id}", "select": ",".join(PAPER_FIELDS), "order": "year.desc,id.desc"}
        resp = self._call("GET", "papers", params=params, headers=self._headers())
        if resp.status_code != 200:
            raise StoreError(f"paper list failed: HTTP {resp.status_code}")
        return resp.json()

    def add_paper(self, row):
        resp = self._call("POST", "papers", params={"select": ",".join(PAPER_FIELDS)}, json=row,
                          headers=self._headers("return=representation"))
        if resp.status_code == 409:
            raise DuplicateError("paper already listed")
        if resp.status_code not in (200, 201):
            raise StoreError(f"paper insert failed: HTTP {resp.status_code}")
        return resp.json()[0]

    def delete_paper(self, user_id, paper_id):
        params = {"id": f"eq.{int(paper_id)}", "user_id": f"eq.{user_id}", "select": "id"}
        resp = self._call("DELETE", "papers", params=params, headers=self._headers("return=representation"))
        if resp.status_code != 200:
            raise StoreError(f"paper delete failed: HTTP {resp.status_code}")
        return bool(resp.json())

    def feed(self, filters, limit, offset=0):
        params = {
            "select": ",".join(FEED_PAPER_FIELDS) + f",profiles!inner({','.join(FEED_STUDENT_FIELDS)})",
            "outcome": "eq.accepted",
            "profiles.is_private": "is.false",
            "profiles.username": "not.is.null",
            "order": "year.desc,created_at.desc,id.desc",
            "limit": str(int(limit)),
            "offset": str(int(offset)),
        }
        if filters.get("college"):
            params["profiles.college"] = f"eq.{filters['college']}"
            params["profiles.hide_college"] = "is.false"
        for key in ("college_ror_id", "country"):
            if filters.get(key):
                if not self.has_institution_cols():
                    return []  # pre-0004 database: nothing can match yet
                col = "college_country" if key == "country" else key
                params[f"profiles.{col}"] = f"eq.{filters[key]}"
                params["profiles.hide_college"] = "is.false"
        if not self.has_institution_cols():
            params["select"] = self._strip(params["select"])
        if filters.get("branch"):
            params["profiles.branch"] = f"eq.{filters['branch']}"
        if filters.get("venue_id"):
            params["venue_id"] = f"eq.{filters['venue_id']}"
        if filters.get("year"):
            params["year"] = f"eq.{int(filters['year'])}"
        if filters.get("verified_only"):
            params["verification"] = "eq.verified_author"
        if filters.get("terms"):
            # terms are [a-z0-9]+ only (explore.keyword_terms), so they are safe inside and=(...)
            params["and"] = "(" + ",".join(f"title.ilike.*{t}*" for t in filters["terms"]) + ")"
        resp = self._call("GET", "papers", params=params, headers=self._headers())
        if (filters.get("country") or filters.get("college_ror_id")) and not self.has_institution_cols():
            return []  # the filter was dropped on retry; nothing can match before migration 0004
        if resp.status_code != 200:
            raise StoreError(f"feed read failed: HTTP {resp.status_code}")
        rows = resp.json()
        for r in rows:
            r["student"] = r.pop("profiles")
        return rows

    # ------------------------------------------------------------ reports
    def add_report(self, row):
        resp = self._call("POST", "outcome_reports", json=self._compat_row(row),
                          headers=self._headers("return=representation"))
        if resp.status_code == 409:
            raise DuplicateError("already reported")
        if resp.status_code not in (200, 201):
            raise StoreError(f"report insert failed: HTTP {resp.status_code}")
        return resp.json()[0]

    def reports_for_venues(self, venue_ids):
        if not venue_ids:
            return []
        # ids are validated against venues.json ([a-z0-9-]) before they reach here.
        params = {"select": ",".join(STATS_FIELDS), "hidden": "is.false",
                  "venue_id": f"in.({','.join(venue_ids)})"}
        resp = self._call("GET", "outcome_reports", params=params, headers=self._headers())
        if resp.status_code != 200:
            raise StoreError(f"report read failed: HTTP {resp.status_code}")
        return resp.json()

    def admin_list_reports(self, limit=100):
        params = {"select": self._fields(REPORT_FIELDS) + ",profiles(email,full_name)",
                  "order": "created_at.desc", "limit": str(limit)}
        resp = self._call("GET", "outcome_reports", params=params, headers=self._headers())
        if resp.status_code != 200:
            raise StoreError(f"admin report list failed: HTTP {resp.status_code}")
        rows = resp.json()
        for r in rows:
            p = r.pop("profiles", None) or {}
            r["reporter_email"], r["reporter_name"] = p.get("email"), p.get("full_name")
        return rows

    def set_report_hidden(self, report_id, hidden):
        resp = self._call("PATCH", f"outcome_reports?id=eq.{int(report_id)}", json={"hidden": bool(hidden)},
                          headers=self._headers("return=representation"))
        if resp.status_code != 200:
            raise StoreError(f"report update failed: HTTP {resp.status_code}")
        rows = resp.json()
        return rows[0] if rows else None


    # ------------------------------------------------------------ usage stats (migration 0005)
    def add_usage_event(self, row):
        resp = self._call("POST", "usage_events", json=row, headers=self._headers("return=minimal"))
        if resp.status_code not in (200, 201, 204):
            raise StoreError(f"usage event insert failed: HTTP {resp.status_code}")

    def usage_stats(self, since):
        resp = self._call("POST", "rpc/admin_usage_stats", json={"since": since.isoformat()},
                          headers=self._headers())
        if resp.status_code != 200:
            raise StoreError(f"usage stats failed: HTTP {resp.status_code}")
        return resp.json()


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
        conn.execute(
            "CREATE TABLE IF NOT EXISTS outcome_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL,"
            " venue_id TEXT, venue_other TEXT, year INTEGER NOT NULL, outcome TEXT NOT NULL, review_weeks REAL,"
            " fee_inr INTEGER, college TEXT, doi TEXT, link TEXT, verified INTEGER NOT NULL DEFAULT 0,"
            " verification TEXT NOT NULL DEFAULT 'self_reported', comment TEXT,"
            " hidden INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)"
        )
        conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS outcome_reports_one_per_venue_year ON outcome_reports"
            " (user_id, coalesce(venue_id, 'other:' || lower(venue_other)), year)"
        )
        report_cols = {r[1] for r in conn.execute("PRAGMA table_info(outcome_reports)")}
        if "verification" not in report_cols:  # pre-0002 local database
            conn.execute("ALTER TABLE outcome_reports ADD COLUMN verification TEXT NOT NULL DEFAULT 'self_reported'")
            conn.execute("UPDATE outcome_reports SET verification = 'doi_found', verified = 0 WHERE verified = 1")
            conn.commit()
        cols = {r[1] for r in conn.execute("PRAGMA table_info(waitlist)")}
        if "source" not in cols:  # file created by the v1 schema
            conn.execute("ALTER TABLE waitlist ADD COLUMN source TEXT NOT NULL DEFAULT 'landing'")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS profiles (id TEXT PRIMARY KEY, email TEXT NOT NULL, username TEXT UNIQUE,"
            " full_name TEXT, avatar_url TEXT, college TEXT, branch TEXT, grad_year INTEGER, linkedin_url TEXT,"
            " github_url TEXT, is_private INTEGER NOT NULL DEFAULT 0, hide_college INTEGER NOT NULL DEFAULT 0,"
            " hide_rejected INTEGER NOT NULL DEFAULT 0, is_admin INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS papers (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL,"
            " report_id INTEGER, title TEXT NOT NULL, venue_id TEXT, venue_other TEXT, year INTEGER NOT NULL,"
            " outcome TEXT NOT NULL, doi TEXT, link TEXT, verified INTEGER NOT NULL DEFAULT 0,"
            " verification TEXT NOT NULL DEFAULT 'self_reported', created_at TEXT NOT NULL)"
        )
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS papers_one_doi_per_user ON papers (user_id, doi)"
                     " WHERE doi IS NOT NULL")
        conn.execute(
            "CREATE TABLE IF NOT EXISTS usage_events (id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " event TEXT NOT NULL DEFAULT 'analyze', country TEXT, signed_in INTEGER NOT NULL DEFAULT 0,"
            " ua_family TEXT NOT NULL DEFAULT 'Other', ok INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL)"
        )
        for table in ("profiles", "outcome_reports"):  # mirrors migration 0004
            cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}
            for col in INSTITUTION_COLS:
                if col not in cols:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} TEXT")
        conn.commit()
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
        return self._profile(row)

    @staticmethod
    def _profile(row):
        row = dict(row)
        for k in ("is_private", "hide_college", "hide_rejected", "is_admin"):
            row[k] = bool(row[k])
        return {k: row.get(k) for k in PROFILE_FIELDS}

    def get_profile_by_username(self, username):
        conn = self._connect()
        try:
            row = conn.execute("SELECT * FROM profiles WHERE username = ?", (username,)).fetchone()
            return self._profile(row) if row else None
        finally:
            conn.close()

    def update_profile(self, user_id, fields):
        cols = ", ".join(f"{k} = ?" for k in fields)
        values = [int(v) if isinstance(v, bool) else v for v in fields.values()]
        conn = self._connect()
        try:
            with conn:
                conn.execute(f"UPDATE profiles SET {cols} WHERE id = ?", [*values, user_id])
            row = conn.execute("SELECT * FROM profiles WHERE id = ?", (user_id,)).fetchone()
        except sqlite3.IntegrityError as exc:
            raise DuplicateError("username taken") from exc
        finally:
            conn.close()
        if not row:
            raise StoreError("profile not found")
        return self._profile(row)

    @staticmethod
    def _paper(row):
        r = dict(row)
        r["verified"] = bool(r["verified"])
        return {k: r.get(k) for k in PAPER_FIELDS}

    def list_papers(self, user_id):
        conn = self._connect()
        try:
            q = "SELECT * FROM papers WHERE user_id = ? ORDER BY year DESC, id DESC"
            return [self._paper(r) for r in conn.execute(q, (user_id,))]
        finally:
            conn.close()

    def add_paper(self, row):
        data = {**row, "created_at": datetime.now(timezone.utc).isoformat()}
        conn = self._connect()
        try:
            with conn:
                cur = conn.execute(f"INSERT INTO papers ({', '.join(data)}) VALUES ({', '.join('?' * len(data))})",
                                   [int(v) if isinstance(v, bool) else v for v in data.values()])
            return self._paper(conn.execute("SELECT * FROM papers WHERE id = ?", (cur.lastrowid,)).fetchone())
        except sqlite3.IntegrityError as exc:
            raise DuplicateError("paper already listed") from exc
        finally:
            conn.close()

    def delete_paper(self, user_id, paper_id):
        conn = self._connect()
        try:
            with conn:
                cur = conn.execute("DELETE FROM papers WHERE id = ? AND user_id = ?", (paper_id, user_id))
            return cur.rowcount > 0
        finally:
            conn.close()

    def feed(self, filters, limit, offset=0):
        where = ["p.outcome = 'accepted'", "pr.is_private = 0", "pr.username IS NOT NULL"]
        args = []
        if filters.get("college"):
            where += ["pr.college = ?", "pr.hide_college = 0"]
            args.append(filters["college"])
        if filters.get("college_ror_id"):
            where += ["pr.college_ror_id = ?", "pr.hide_college = 0"]
            args.append(filters["college_ror_id"])
        if filters.get("country"):
            where += ["pr.college_country = ?", "pr.hide_college = 0"]
            args.append(filters["country"])
        if filters.get("branch"):
            where.append("pr.branch = ?")
            args.append(filters["branch"])
        if filters.get("venue_id"):
            where.append("p.venue_id = ?")
            args.append(filters["venue_id"])
        if filters.get("year"):
            where.append("p.year = ?")
            args.append(int(filters["year"]))
        if filters.get("verified_only"):
            where.append("p.verification = 'verified_author'")
        for t in filters.get("terms") or []:
            where.append("lower(p.title) LIKE ?")
            args.append(f"%{t}%")
        q = (f"SELECT {', '.join('p.' + c for c in FEED_PAPER_FIELDS)}, "
             f"{', '.join('pr.' + c + ' AS s_' + c for c in FEED_STUDENT_FIELDS)} "
             f"FROM papers p JOIN profiles pr ON pr.id = p.user_id WHERE {' AND '.join(where)} "
             f"ORDER BY p.year DESC, p.created_at DESC, p.id DESC LIMIT ? OFFSET ?")
        conn = self._connect()
        try:
            out = []
            for r in conn.execute(q, [*args, int(limit), int(offset)]):
                r = dict(r)
                student = {c: r.pop("s_" + c) for c in FEED_STUDENT_FIELDS}
                student["hide_college"] = bool(student["hide_college"])
                out.append({**r, "student": student})
            return out
        finally:
            conn.close()

    def set_admin(self, user_id, is_admin=True):
        """Dev/test helper. In Supabase, set profiles.is_admin in the SQL editor instead."""
        conn = self._connect()
        try:
            with conn:
                conn.execute("UPDATE profiles SET is_admin = ? WHERE id = ?", (int(is_admin), user_id))
        finally:
            conn.close()

    @staticmethod
    def _report(row):
        r = dict(row)
        r["verified"], r["hidden"] = bool(r["verified"]), bool(r["hidden"])
        return r

    def add_report(self, row):
        data = {**row, "created_at": datetime.now(timezone.utc).isoformat()}
        cols = ", ".join(data)
        conn = self._connect()
        try:
            with conn:
                cur = conn.execute(f"INSERT INTO outcome_reports ({cols}) VALUES ({', '.join('?' * len(data))})",
                                   [int(v) if isinstance(v, bool) else v for v in data.values()])
            return self._report(conn.execute("SELECT * FROM outcome_reports WHERE id = ?",
                                             (cur.lastrowid,)).fetchone())
        except sqlite3.IntegrityError as exc:
            raise DuplicateError("already reported") from exc
        finally:
            conn.close()

    def reports_for_venues(self, venue_ids):
        if not venue_ids:
            return []
        conn = self._connect()
        try:
            q = (f"SELECT {', '.join(STATS_FIELDS)} FROM outcome_reports WHERE hidden = 0"
                 f" AND venue_id IN ({', '.join('?' * len(venue_ids))})")
            return [self._report({**dict(r), "hidden": 0}) for r in conn.execute(q, list(venue_ids))]
        finally:
            conn.close()

    def admin_list_reports(self, limit=100):
        conn = self._connect()
        try:
            q = ("SELECT r.*, p.email AS reporter_email, p.full_name AS reporter_name FROM outcome_reports r"
                 " LEFT JOIN profiles p ON p.id = r.user_id ORDER BY r.id DESC LIMIT ?")
            return [self._report(r) for r in conn.execute(q, (limit,))]
        finally:
            conn.close()

    def set_report_hidden(self, report_id, hidden):
        conn = self._connect()
        try:
            with conn:
                conn.execute("UPDATE outcome_reports SET hidden = ? WHERE id = ?", (int(bool(hidden)), report_id))
            row = conn.execute("SELECT * FROM outcome_reports WHERE id = ?", (report_id,)).fetchone()
            return self._report(row) if row else None
        finally:
            conn.close()


    # ------------------------------------------------------------ usage stats
    def add_usage_event(self, row, created_at=None):
        conn = self._connect()
        try:
            with conn:
                conn.execute(
                    "INSERT INTO usage_events (event, country, signed_in, ua_family, ok, created_at)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (row.get("event", "analyze"), row.get("country"), int(bool(row.get("signed_in"))),
                     row.get("ua_family", "Other"), int(bool(row.get("ok", True))),
                     created_at or datetime.now(timezone.utc).isoformat()),
                )
        finally:
            conn.close()

    def usage_stats(self, since):
        """Same shape as the Supabase admin_usage_stats function. Timestamps are stored as UTC ISO strings."""
        s = since.astimezone(timezone.utc).isoformat()
        conn = self._connect()
        try:
            def daily(sql):
                return [{"day": d, "n": n} for d, n in conn.execute(sql, (s,))]
            return {
                "searches": daily("SELECT substr(created_at, 1, 10) d, count(*) FROM usage_events"
                                  " WHERE event = 'analyze' AND created_at >= ? GROUP BY d ORDER BY d"),
                "signups": daily("SELECT substr(created_at, 1, 10) d, count(*) FROM profiles"
                                 " WHERE is_admin = 0 AND created_at >= ? GROUP BY d ORDER BY d"),
                "reports": daily("SELECT substr(created_at, 1, 10) d, count(*) FROM outcome_reports"
                                 " WHERE created_at >= ? GROUP BY d ORDER BY d"),
                "countries": [{"country": c, "n": n} for c, n in conn.execute(
                    "SELECT country, count(*) n FROM usage_events WHERE event = 'analyze' AND created_at >= ?"
                    " GROUP BY country ORDER BY n DESC, country IS NULL, country LIMIT 10", (s,))],
            }
        finally:
            conn.close()


def make_store():
    if config.supabase_configured():
        return SupabaseStore(config.SUPABASE_URL, config.SUPABASE_SERVICE_KEY)
    if os.getenv("RENDER") == "true":
        log.error("SUPABASE_URL/SUPABASE_SERVICE_KEY not set on Render: falling back to ephemeral SQLite")
    return SqliteStore(config.DB_PATH)
