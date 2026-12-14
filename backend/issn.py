"""ISSN checks for journal risk signals.

Two layers:
1. Format: an ISSN is 7 digits plus a mod-11 check character (0-9 or X). A bad check digit is a
   strong sign of a made-up ISSN, which predatory journals often print.
2. Ownership: for a well-formed ISSN, ask DOAJ and OpenAlex which journal it belongs to and compare
   titles. Results are cached for 7 days (in memory and in a small JSON file).

Lookups never run inside a request: the request path only reads the cache, and misses are queued for
a background thread. So a cold cache means "no ISSN signal yet", never a slow /api/analyze.
"""
import json
import logging
import re
import threading
import time
import unicodedata
from difflib import SequenceMatcher
from pathlib import Path

import requests

log = logging.getLogger(__name__)

TTL_SECONDS = 7 * 24 * 3600
UA = "Nivaya/1.0 (https://nivaya.xyz; mailto:support@nivaya.xyz)"
DOAJ_URL = "https://doaj.org/api/search/journals/issn:{issn}"
OPENALEX_URL = "https://api.openalex.org/sources"

MATCH, MISMATCH, UNKNOWN = "match", "mismatch", "unknown"

_ISSN_RE = re.compile(r"^(\d{4})-?(\d{3}[\dX])$")


# ------------------------------------------------------------------ format

def normalize(value):
    """'2169 3536' / '21693536' / '2169-3536' -> '2169-3536'. None if it isn't 8 ISSN characters."""
    if not isinstance(value, str):
        return None
    s = re.sub(r"[\s‐-―-]", "", value.strip().upper())
    m = _ISSN_RE.match(s)
    return f"{m.group(1)}-{m.group(2)}" if m else None


def is_valid(value):
    """True if the ISSN is well formed and its check character is right (ISO 3297, mod 11)."""
    issn = normalize(value)
    if not issn:
        return False
    digits = issn.replace("-", "")
    total = sum(int(d) * w for d, w in zip(digits[:7], range(8, 1, -1)))
    check = (11 - total % 11) % 11
    return digits[7] == ("X" if check == 10 else str(check))


# ------------------------------------------------------------------ titles

_STOP = {"the", "of", "and", "for", "in", "on", "a", "an", "journal", "international"}


def _norm_title(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    t = t.replace("&", " and ")
    t = re.sub(r"\(.*?\)", " ", t)  # "(Elsevier)", "(INDICON)"
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return " ".join(w for w in t.split() if w not in _STOP)


def titles_match(ours, theirs):
    """Loose title comparison: ignores case, punctuation, accents, bracketed notes and filler words."""
    a, b = _norm_title(ours), _norm_title(theirs)
    if not a or not b:
        return False
    if a == b:
        return True
    shorter, longer = sorted((a, b), key=len)
    # "Measurement Sensors" vs "Measurement: Sensors"; subtitle added or dropped on one side.
    if len(shorter) >= 8 and longer.startswith(shorter):
        return True
    return SequenceMatcher(None, a, b).ratio() >= 0.88


# ------------------------------------------------------------------ lookups

def doaj_titles(issn, http=requests):
    """Titles DOAJ lists for this ISSN. [] if not in DOAJ. None if DOAJ couldn't be reached."""
    try:
        resp = http.get(DOAJ_URL.format(issn=issn), headers={"User-Agent": UA}, timeout=8)
        if resp.status_code == 404:
            return []
        if resp.status_code != 200:
            return None
        results = resp.json().get("results") or []
    except (requests.RequestException, ValueError, AttributeError):
        return None
    titles = []
    for r in results:
        bib = (r or {}).get("bibjson") or {}
        titles += [t for t in (bib.get("title"), bib.get("alternative_title")) if t]
    return titles


def openalex_titles(issn, http=requests):
    """Titles OpenAlex lists for this ISSN. [] if unknown. None if OpenAlex couldn't be reached."""
    try:
        resp = http.get(OPENALEX_URL, params={"filter": f"issn:{issn}", "per-page": 5},
                        headers={"User-Agent": UA}, timeout=8)
        if resp.status_code != 200:
            return None
        results = resp.json().get("results") or []
    except (requests.RequestException, ValueError, AttributeError):
        return None
    titles = []
    for r in results:
        r = r or {}
        titles += [t for t in [r.get("display_name"), *(r.get("alternate_titles") or [])] if t]
    return titles


def lookup(issn, title, http=requests):
    """{"status": match|mismatch|unknown, "source": ..., "found_title": ...} for one ISSN."""
    found = []
    reached = False
    for source, fn in (("DOAJ", doaj_titles), ("OpenAlex", openalex_titles)):
        titles = fn(issn, http=http)
        if titles is None:
            continue
        reached = True
        for t in titles:
            if titles_match(title, t):
                return {"status": MATCH, "source": source, "found_title": t}
        found += [(source, t) for t in titles]
    if found:
        source, t = found[0]
        return {"status": MISMATCH, "source": source, "found_title": t}
    # Not listed anywhere (or nothing reachable): no signal either way.
    return {"status": UNKNOWN, "source": None, "found_title": None, "reached": reached}


# ------------------------------------------------------------------ cache + background checks

class IssnChecker:
    """Cached ISSN-to-title checks. Request code calls result(); lookups happen in a worker thread."""

    def __init__(self, cache_path=None, http=requests, ttl=TTL_SECONDS, clock=time.time, background=True):
        self.cache_path = Path(cache_path) if cache_path else None
        self.http = http
        self.ttl = ttl
        self.clock = clock
        self.background = background
        self._lock = threading.Lock()
        self._pending = set()
        self._cache = self._load()

    # cache entries: "issn|normalised title" -> {"status", "source", "found_title", "checked_at"}
    @staticmethod
    def _key(issn, title):
        return f"{issn}|{_norm_title(title)}"

    def _load(self):
        if not self.cache_path or not self.cache_path.exists():
            return {}
        try:
            data = json.loads(self.cache_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _save(self):
        if not self.cache_path:
            return
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._cache, ensure_ascii=False, indent=0), encoding="utf-8")
            tmp.replace(self.cache_path)
        except OSError as e:
            log.warning("ISSN cache not saved: %s", e)

    def _fresh(self, entry):
        return entry and self.clock() - entry.get("checked_at", 0) < self.ttl

    def cached(self, issn, title):
        with self._lock:
            entry = self._cache.get(self._key(issn, title))
        return entry if self._fresh(entry) else None

    def check_now(self, issn, title):
        """Look up (or reuse a fresh cache entry) synchronously. Used by the worker and by scripts."""
        hit = self.cached(issn, title)
        if hit:
            return hit
        entry = lookup(issn, title, http=self.http)
        # Don't cache "couldn't reach either API": try again on the next pass instead of in 7 days.
        if entry["status"] == UNKNOWN and not entry.get("reached"):
            return entry
        entry["checked_at"] = self.clock()
        with self._lock:
            self._cache[self._key(issn, title)] = entry
            self._save()
        return entry

    def result(self, issn, title):
        """Cached result for the request path. On a miss, queue a background lookup and return None."""
        hit = self.cached(issn, title)
        if hit or not self.background:
            return hit
        self._queue([(issn, title)])
        return None

    def _queue(self, items):
        with self._lock:
            new = [(i, t) for i, t in items if (i, t) not in self._pending]
            self._pending.update(new)
        if new:
            threading.Thread(target=self._run, args=(new,), daemon=True).start()

    def _run(self, items):
        for issn, title in items:
            try:
                self.check_now(issn, title)
            except Exception:  # never let a lookup crash the worker
                log.exception("ISSN lookup failed for %s", issn)
            finally:
                with self._lock:
                    self._pending.discard((issn, title))
            time.sleep(0.3)  # be polite to DOAJ and OpenAlex

    def wait(self, timeout=None):
        """Block until queued lookups finish (tests and scripts). True if the queue emptied in time."""
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            with self._lock:
                if not self._pending:
                    return True
            if deadline is not None and time.monotonic() > deadline:
                return False
            time.sleep(0.02)

    def warm(self, venues):
        """Queue checks for every valid ISSN in the venue list (called once at startup)."""
        items = [(issn, v["name"]) for v in venues for issn in venue_issns(v)
                 if is_valid(issn) and not self.cached(normalize(issn), v["name"])]
        items = [(normalize(i), t) for i, t in items]
        if items and self.background:
            self._queue(items)


def venue_issns(venue):
    """The venue's print and electronic ISSNs, as written in venues.json."""
    return [venue[k] for k in ("issn", "eissn") if venue.get(k)]
