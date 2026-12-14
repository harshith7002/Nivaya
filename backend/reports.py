"""Outcome reports: validation, link/DOI parsing, Crossref verification and venue stats."""
import json
import re
import statistics
from collections import Counter
from datetime import date
from urllib.parse import quote, urlparse

import requests

import config
import countries
import fx
import institutions
from names import is_author
from profanity import contains_profanity

OUTCOMES = ("accepted", "rejected", "withdrawn")
MIN_REPORTS_FOR_STATS = 3
MIN_COLLEGE_COUNT = 2  # never single out one student's college
COMMENT_MAX = 300
CROSSREF_UA = "Nivaya/1.0 (https://nivaya.xyz; mailto:support@nivaya.xyz)"

DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s\"<>?#]+)", re.IGNORECASE)
IEEE_RE = re.compile(r"ieeexplore\.ieee\.org/(?:abstract/)?document/(\d+)", re.IGNORECASE)
ARXIV_RE = re.compile(r"arxiv\.org/(?:abs|pdf)/([\w.\-/]+?)(?:v\d+)?(?:\.pdf)?/?$", re.IGNORECASE)
URL_IN_TEXT = re.compile(r"(https?://|www\.)", re.IGNORECASE)


def load_colleges(path=None):
    path = path or (config.DATA_DIR / "colleges.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)["colleges"]


# ---------------------------------------------------------------- links

class LinkError(ValueError):
    pass


def parse_link(raw):
    """Return {"link", "doi", "kind"} for a DOI, IEEE Xplore or arXiv reference, or raise LinkError."""
    raw = (raw or "").strip()
    if not raw:
        return {"link": None, "doi": None, "kind": None}
    if len(raw) > 500:
        raise LinkError("Link is too long.")

    if raw.lower().startswith(("http://", "https://")):
        host = (urlparse(raw).hostname or "").lower()
        m = DOI_RE.search(raw)
        if m and host.endswith(("doi.org", "springer.com", "acm.org", "tandfonline.com", "wiley.com",
                                 "ieee.org", "sciencedirect.com", "nature.com", "iop.org", "aip.org")):
            doi = _clean_doi(m.group(1))
            return {"link": f"https://doi.org/{doi}", "doi": doi, "kind": "doi"}
        if (m := IEEE_RE.search(raw)) and host.endswith("ieee.org"):
            return {"link": f"https://ieeexplore.ieee.org/document/{m.group(1)}", "doi": None, "kind": "ieee"}
        if (m := ARXIV_RE.search(raw)) and host.endswith("arxiv.org"):
            return {"link": f"https://arxiv.org/abs/{m.group(1)}", "doi": None, "kind": "arxiv"}
        raise LinkError("Use a DOI, IEEE Xplore or arXiv link.")

    raw_doi = re.sub(r"^doi:\s*", "", raw, flags=re.IGNORECASE)
    m = DOI_RE.fullmatch(raw_doi) or DOI_RE.match(raw_doi)
    if m and m.group(1) == raw_doi:
        doi = _clean_doi(raw_doi)
        return {"link": f"https://doi.org/{doi}", "doi": doi, "kind": "doi"}
    raise LinkError("Use a DOI (like 10.1109/ACCESS.2024.1234567), or an IEEE Xplore or arXiv link.")


def _clean_doi(doi):
    return doi.rstrip(".,;)").lower()


SELF_REPORTED = "self_reported"   # no DOI, IEEE/arXiv link, unknown DOI or Crossref unreachable
DOI_FOUND = "doi_found"           # Crossref knows the DOI, but the user's name isn't among its authors
VERIFIED_AUTHOR = "verified_author"  # Crossref knows the DOI and lists the user as an author
VERIFICATIONS = (SELF_REPORTED, DOI_FOUND, VERIFIED_AUTHOR)


def crossref_work(doi, http=requests):
    """The Crossref 'message' for a DOI, or None if unknown or unreachable."""
    if not doi:
        return None
    try:
        resp = http.get(f"https://api.crossref.org/works/{quote(doi, safe='/')}",
                        headers={"User-Agent": CROSSREF_UA}, timeout=8)
        if resp.status_code != 200:
            return None
        msg = resp.json().get("message")
    except (requests.RequestException, ValueError, AttributeError):
        return None
    return msg if isinstance(msg, dict) else None


def check_doi(doi, user_name, http=requests):
    """Verification level for a report: verified_author, doi_found or self_reported."""
    work = crossref_work(doi, http=http)
    if work is None:
        return SELF_REPORTED
    return VERIFIED_AUTHOR if is_author(user_name, work.get("author")) else DOI_FOUND


# ---------------------------------------------------------------- validation

def _num(value, lo, hi, integer=False):
    if value in (None, ""):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError):
        raise ValueError
    if n != n or not (lo <= n <= hi):  # NaN or out of range
        raise ValueError
    return int(round(n)) if integer else round(n, 1)


def _text(body, key):
    v = body.get(key)
    return v.strip() if isinstance(v, str) else ""


def clean_venue(body, venue_ids, row, errors):
    """venue_id from the list, or 'other' + venue_other. Writes row/errors in place."""
    venue_id, venue_other = body.get("venue_id"), _text(body, "venue_other")
    if venue_id == "other" or not venue_id:
        if not 3 <= len(venue_other) <= 200:
            errors["venue"] = "Pick a venue, or choose Other and type its name (3-200 characters)."
        elif contains_profanity(venue_other):
            errors["venue"] = "Please use the venue's real name."
        row["venue_id"], row["venue_other"] = None, venue_other
    elif venue_id in venue_ids:
        row["venue_id"], row["venue_other"] = venue_id, None
    else:
        errors["venue"] = "Unknown venue."


_legacy = None


def legacy_colleges():
    """Old dropdown name -> ROR match (cached)."""
    global _legacy
    if _legacy is None:
        _legacy = institutions.load_legacy()
    return _legacy


def clean_college(body, colleges, row, errors, directory=None):
    """Institution -> row college / college_ror_id / college_country.

    New clients send body["institution"] (see institutions.clean_institution). Older clients send
    college from the old list (mapped to its ROR id via data/college_ror.json), 'other' + college_other
    (+ optional college_country), or empty.
    """
    if "institution" in body:
        institutions.clean_institution(body, row, errors, directory)
        return
    college, college_other = body.get("college"), _text(body, "college_other")
    if college == "other":
        if not 3 <= len(college_other) <= 150:
            errors["college"] = "Type your college name (3-150 characters)."
        elif contains_profanity(college_other):
            errors["college"] = "Please use your college's real name."
        row.update(college=college_other, college_ror_id=None,
                   college_country=countries.clean(body.get("college_country")))
    elif college in colleges:
        match = legacy_colleges().get(college)
        row.update(college=college, college_ror_id=match["ror_id"] if match else None, college_country="IN")
    elif not college:
        row.update(college=None, college_ror_id=None, college_country=None)
    else:
        errors["college"] = "Pick a college from the list, or Other."


def validate_report(body, venue_ids, colleges, today=None, directory=None, rates=None):
    """Return (clean_row, errors). The row has no user_id/verified yet."""
    today = today or date.today()
    errors, row = {}, {}
    if not isinstance(body, dict):
        return None, {"_": "Send a JSON body."}

    clean_venue(body, venue_ids, row, errors)

    try:
        year = int(body.get("year"))
        if not 2000 <= year <= today.year:
            raise ValueError
        row["year"] = year
    except (TypeError, ValueError):
        errors["year"] = f"Year must be between 2000 and {today.year}."

    if body.get("outcome") in OUTCOMES:
        row["outcome"] = body["outcome"]
    else:
        errors["outcome"] = "Choose accepted, rejected or withdrawn."

    try:
        row["review_weeks"] = _num(body.get("review_weeks"), 0, 104)
    except ValueError:
        errors["review_weeks"] = "Review time must be 0-104 weeks."
    # Fee: stored in INR. New clients may send {"fee": amount, "fee_currency": "USD"}; it is converted.
    if body.get("fee_currency") not in (None, "", "INR") or body.get("fee") not in (None, ""):
        currency = body.get("fee_currency") or "INR"
        rates = rates or fx.load_rates()["rates"]
        try:
            if currency not in fx.CURRENCIES:
                raise ValueError
            amount = _num(body.get("fee"), 0, 1e9)
            inr = None if amount is None else int(round(amount / rates[currency] * rates["INR"]))
            if inr is not None and inr > 500000:
                raise ValueError
            row["fee_inr"] = inr
        except ValueError:
            errors["fee_inr"] = "Fee must be 0 or more (and under about US$5,400)."
    else:
        try:
            row["fee_inr"] = _num(body.get("fee_inr"), 0, 500000, integer=True)
        except ValueError:
            errors["fee_inr"] = "Fee must be between ₹0 and ₹5,00,000."

    clean_college(body, colleges, row, errors, directory)

    try:
        row.update({k: v for k, v in parse_link(body.get("link")).items() if k in ("link", "doi")})
    except LinkError as exc:
        errors["link"] = str(exc)

    comment = body.get("comment") or ""
    if not isinstance(comment, str):
        comment = ""
    comment = re.sub(r"\s+", " ", comment).strip()
    if len(comment) > COMMENT_MAX:
        errors["comment"] = f"Comment must be {COMMENT_MAX} characters or fewer."
    elif URL_IN_TEXT.search(comment):
        errors["comment"] = "Please put links in the link field, not the comment."
    elif contains_profanity(comment):
        errors["comment"] = "Please remove offensive language from your comment."
    row["comment"] = comment or None

    return (None if errors else row), errors


# ---------------------------------------------------------------- stats

def _median(values):
    vals = [v for v in values if v is not None]
    return round(statistics.median(vals), 1) if vals else None


def venue_stats(rows):
    """rows: visible reports for ONE venue. Returns the public aggregate."""
    n = len(rows)
    if n < MIN_REPORTS_FOR_STATS:
        return {"n": n, "enough": False, "needed": MIN_REPORTS_FOR_STATS - n}

    outcomes = Counter(r["outcome"] for r in rows)
    decided = outcomes["accepted"] + outcomes["rejected"]
    fee = _median(r.get("fee_inr") for r in rows)

    colleges = Counter()
    display = {}
    for r in rows:
        if r["outcome"] == "accepted" and r.get("college"):
            key = r["college"].strip().lower()
            colleges[key] += 1
            display.setdefault(key, r["college"].strip())
    top = None
    if colleges:
        key, count = max(colleges.items(), key=lambda kv: (kv[1], kv[0]))
        if count >= MIN_COLLEGE_COUNT:
            top = {"name": display[key], "count": count}

    return {
        "n": n,
        "enough": True,
        "accepted": outcomes["accepted"],
        "rejected": outcomes["rejected"],
        "withdrawn": outcomes["withdrawn"],
        "acceptance_rate": round(outcomes["accepted"] / decided, 2) if decided else None,
        "median_review_weeks": _median(r.get("review_weeks") for r in rows),
        "median_fee_inr": int(fee) if fee is not None else None,
        "verified": sum(1 for r in rows if r.get("verification") == VERIFIED_AUTHOR),  # author-matched only
        "top_college": top,
    }


def stats_by_venue(rows, venue_ids):
    grouped = {vid: [] for vid in venue_ids}
    for r in rows:
        if r.get("venue_id") in grouped and not r.get("hidden"):
            grouped[r["venue_id"]].append(r)
    return {vid: venue_stats(rs) for vid, rs in grouped.items()}
