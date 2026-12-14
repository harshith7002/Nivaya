"""Phase 3: /explore feed filters and the college leaderboard.

The feed lists ACCEPTED papers from PUBLIC profiles that have a username. A student who hides their
college is never shown with it and never matches a college filter or counts on the leaderboard.
"""
import re
from collections import Counter, defaultdict
from datetime import date

import countries
import institutions
import reports

PAGE_SIZE = 20
MAX_PAGE = 100
LEADERBOARD_SIZE = 20
LEADERBOARD_SCAN = 5000  # verified accepted papers read per year; plenty for now


class FilterError(ValueError):
    def __init__(self, field, msg):
        super().__init__(msg)
        self.field = field


def keyword_terms(q):
    """'Deep-learning, CNN!' -> ['deep', 'learning', 'cnn']. Only [a-z0-9] reaches the database."""
    words = re.findall(r"[a-z0-9]+", (q or "").lower()[:80])
    return [w for w in dict.fromkeys(words) if len(w) >= 2][:5]


def parse_filters(args, venue_ids, today=None):
    """Query-string args -> (filters dict, page). Raises FilterError for bad values."""
    today = today or date.today()
    f = {}
    college = (args.get("college") or "").strip()
    if college:
        if len(college) > 150:
            raise FilterError("college", "College name is too long.")
        rid = institutions.ror_id(college) if ("ror.org/" in college or institutions.ROR_ID_RE.match(college)) else None
        if rid:
            f["college_ror_id"] = rid
        else:
            f["college"] = college
    country = (args.get("country") or "").strip()
    if country:
        code = countries.clean(country)
        if not code:
            raise FilterError("country", "Unknown country code.")
        f["country"] = code
    branch = (args.get("branch") or "").strip()
    if branch:
        if len(branch) > 30:
            raise FilterError("branch", "Branch is too long.")
        f["branch"] = branch
    venue = (args.get("venue") or "").strip()
    if venue:
        if venue not in venue_ids:
            raise FilterError("venue", "Unknown venue.")
        f["venue_id"] = venue
    year = (args.get("year") or "").strip()
    if year:
        try:
            y = int(year)
            if not 2000 <= y <= today.year + 1:
                raise ValueError
        except ValueError:
            raise FilterError("year", f"Year must be between 2000 and {today.year + 1}.") from None
        f["year"] = y
    terms = keyword_terms(args.get("q"))
    if terms:
        f["terms"] = terms
    try:
        page = int(args.get("page") or 1)
    except ValueError:
        page = 1
    return f, min(max(page, 1), MAX_PAGE)


def feed_item(row, venue_by_id):
    """row: store.feed() row -> public JSON. Never includes user ids or emails."""
    s = row["student"]
    venue = venue_by_id.get(row.get("venue_id")) or {}
    return {
        "id": row["id"],
        "title": row["title"],
        "year": row["year"],
        "venue_id": row.get("venue_id") if venue else None,
        "venue_name": venue.get("name") or row.get("venue_other"),
        "doi": row.get("doi"),
        "link": row.get("link"),
        "verification": row.get("verification") or reports.SELF_REPORTED,
        "student": {
            "username": s["username"],
            "full_name": s.get("full_name"),
            "avatar_url": s.get("avatar_url"),
            "college": None if s.get("hide_college") else s.get("college"),
            "college_ror_id": None if s.get("hide_college") else s.get("college_ror_id"),
            "college_country": None if s.get("hide_college") else s.get("college_country"),
            "branch": s.get("branch"),
        },
    }


def leaderboard(rows, size=LEADERBOARD_SIZE):
    """rows: verified accepted papers for one year (store.feed rows).

    A paper counts once per college even if several co-authors from that college list it
    (deduplicated by DOI). Colleges are grouped by ROR id when known, else case-insensitively by name;
    a name used by a ROR-tagged profile joins that ROR group (old profiles from before ROR).
    """
    papers, students, spellings = defaultdict(set), defaultdict(set), defaultdict(Counter)
    ror_of_name, country = {}, {}
    for r in rows:
        s = r["student"]
        if s.get("college_ror_id") and s.get("college"):
            ror_of_name.setdefault(re.sub(r"\s+", " ", s["college"].strip().lower()), s["college_ror_id"])
    for r in rows:
        s = r["student"]
        college = (s.get("college") or "").strip()
        if not college or s.get("hide_college") or r.get("verification") != reports.VERIFIED_AUTHOR:
            continue
        name_key = re.sub(r"\s+", " ", college.lower())
        rid = s.get("college_ror_id") or ror_of_name.get(name_key)
        key = f"ror:{rid}" if rid else name_key
        if s.get("college_country"):
            country.setdefault(key, s["college_country"])
        papers[key].add(r.get("doi") or f"id:{r['id']}")
        students[key].add(s["username"])
        spellings[key][college] += 1
    ranked = sorted(papers, key=lambda k: (-len(papers[k]), -len(students[k]), k))[:size]
    out, last, rank = [], None, 0
    for i, k in enumerate(ranked, 1):
        score = (len(papers[k]), len(students[k]))
        if score != last:  # ties share a rank: 1, 2, 2, 4
            rank, last = i, score
        out.append({"rank": rank, "college": spellings[k].most_common(1)[0][0],
                    "ror_id": k[4:] if k.startswith("ror:") else None, "country": country.get(k),
                    "papers": len(papers[k]), "students": len(students[k])})
    return out
