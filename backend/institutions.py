"""Institutions from ROR (ror.org), the open registry of research organisations.

Students pick their institution by searching ROR; we store its ROR id, display name and country.
Old profiles and reports picked from a fixed Indian college list; data/college_ror.json maps those
names to ROR ids so they keep working (and count on the same leaderboard row as new picks).
"""
import json
import logging
import re
import threading
import time

import requests

import config
import countries

log = logging.getLogger("nivaya.institutions")

ROR_API = "https://api.ror.org/v2/organizations"
ROR_ID_RE = re.compile(r"^0[a-z0-9]{6}[0-9]{2}$")  # ROR ids: '0' + 6 base32 chars + 2 check digits
SEARCH_TTL = 24 * 3600
RESOLVE_TTL = 7 * 24 * 3600
MAX_RESULTS = 8
NOT_FOUND = object()


class LookupUnavailable(Exception):
    """ROR could not be reached; callers fall back to what the client sent."""


def ror_id(value):
    """Accepts '02qyf5152' or 'https://ror.org/02qyf5152'; returns the bare id or None."""
    if not isinstance(value, str):
        return None
    v = value.strip().lower().rsplit("/", 1)[-1]
    return v if ROR_ID_RE.match(v) else None


def org_summary(org):
    """ROR v2 organisation -> {ror_id, name, country_code, country, city, acronym}."""
    names = org.get("names") or []
    display = next((n["value"] for n in names if "ror_display" in n.get("types", [])), None)
    acronym = next((n["value"] for n in names if "acronym" in n.get("types", [])), None)
    loc = ((org.get("locations") or [{}])[0] or {}).get("geonames_details") or {}
    return {
        "ror_id": ror_id(org.get("id", "")),
        "name": display or (names[0]["value"] if names else ""),
        "country_code": countries.clean(loc.get("country_code")),
        "country": loc.get("country_name"),
        "city": loc.get("name"),
        "acronym": acronym,
    }


def load_legacy(path=None):
    """Old dropdown name -> {ror_id, name, country_code} (or None when no exact ROR match)."""
    path = path or (config.DATA_DIR / "college_ror.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)["colleges"]


class RorDirectory:
    """Search and resolve ROR organisations with a small in-memory TTL cache."""

    def __init__(self, http=None, clock=time.time, timeout=8, enabled=True):
        self.http = http or requests.Session()
        self.clock = clock
        self.timeout = timeout
        self.enabled = enabled
        self._cache = {}
        self._lock = threading.Lock()

    def _cached(self, key, ttl, fetch):
        now = self.clock()
        with self._lock:
            hit = self._cache.get(key)
            if hit and now - hit[0] < ttl:
                return hit[1]
        value = fetch()
        with self._lock:
            if len(self._cache) > 5000:
                self._cache.clear()
            self._cache[key] = (now, value)
        return value

    def _get(self, url, params=None):
        if not self.enabled:
            raise LookupUnavailable("ROR lookups are off")
        try:
            resp = self.http.get(url, params=params, timeout=self.timeout,
                                 headers={"User-Agent": "Nivaya (https://nivaya.xyz)"})
        except requests.RequestException as exc:
            raise LookupUnavailable(str(exc)) from exc
        if resp.status_code == 404:
            return None
        if resp.status_code != 200:
            raise LookupUnavailable(f"HTTP {resp.status_code}")
        try:
            return resp.json()
        except ValueError as exc:
            raise LookupUnavailable("bad JSON") from exc

    def search(self, query):
        """Active organisations matching the query, best first."""
        q = re.sub(r"\s+", " ", query or "").strip()[:100]
        if len(q) < 2:
            return []

        def fetch():
            data = self._get(ROR_API, {"query": q, "filter": "status:active"}) or {}
            return [s for s in (org_summary(o) for o in data.get("items", [])[:MAX_RESULTS]) if s["ror_id"]]
        return self._cached(("search", q.lower()), SEARCH_TTL, fetch)

    def resolve(self, rid):
        """Organisation summary, NOT_FOUND, or raises LookupUnavailable."""
        def fetch():
            org = self._get(f"{ROR_API}/{rid}")
            return org_summary(org) if org else NOT_FOUND
        return self._cached(("org", rid), RESOLVE_TTL, fetch)


def _clean_name(name):
    from reports import contains_profanity  # local import: reports imports this module
    name = re.sub(r"\s+", " ", name).strip() if isinstance(name, str) else ""
    if not 3 <= len(name) <= 150:
        return None, "Type your institution's name (3-150 characters)."
    if contains_profanity(name):
        return None, "Please use your institution's real name."
    return name, None


def clean_institution(body, row, errors, directory=None):
    """body["institution"] -> row college / college_ror_id / college_country, or errors["college"].

    Accepts {"ror_id": "..."} (name and country come from ROR; the client's name/country_code are used
    only if ROR can't be reached), {"name": "...", "country_code": "XX"} for an institution not in ROR,
    or null to clear it.
    """
    inst = body.get("institution")
    if inst in (None, "", {}):
        row.update(college=None, college_ror_id=None, college_country=None)
        return
    if not isinstance(inst, dict):
        errors["college"] = "Pick your institution from the search results."
        return
    raw_id = inst.get("ror_id")
    if raw_id:
        rid = ror_id(raw_id)
        if not rid:
            errors["college"] = "That isn't a valid ROR id."
            return
        try:
            org = directory.resolve(rid) if directory else None
        except LookupUnavailable:
            org = None
        if org is NOT_FOUND:
            errors["college"] = "We couldn't find that institution in ROR. Search again or type it in."
            return
        if org is None:  # ROR unreachable: trust the client's copy after validating it
            name, msg = _clean_name(inst.get("name"))
            if msg:
                errors["college"] = msg
                return
            org = {"name": name, "country_code": countries.clean(inst.get("country_code"))}
        row.update(college=org["name"][:150], college_ror_id=rid, college_country=org.get("country_code"))
        return
    name, msg = _clean_name(inst.get("name"))
    country = countries.clean(inst.get("country_code"))
    if msg:
        errors["college"] = msg
    elif not country:
        errors["college"] = "Pick the country your institution is in."
    else:
        row.update(college=name, college_ror_id=None, college_country=country)
