"""Public profiles (Phase 2): profile edits, papers, privacy-filtered public view."""
import re
from datetime import date

import reports
from names import is_author
from profanity import contains_profanity

USERNAME_RE = re.compile(r"^[a-z0-9_]{3,30}$")
RESERVED_USERNAMES = {
    "admin", "administrator", "api", "app", "about", "account", "default", "explore", "help", "login", "logout", "me",
    "moderator", "nivaya", "null", "privacy", "profile", "root", "settings", "signin", "signup", "staff",
    "support", "system", "terms", "undefined", "user", "users", "www",
}
BRANCHES = [
    "CSE", "CSE (AI & ML)", "CSE (Data Science)", "AI & DS", "IT", "ECE", "EEE", "EIE", "Mechanical", "Civil",
    "Chemical", "Biotechnology", "Aerospace", "Metallurgy", "Mathematics & Computing", "Engineering Physics",
]
MAX_PAPERS = 50
PRIVACY_FLAGS = ("is_private", "hide_college", "hide_rejected")

LINKEDIN_RE = re.compile(r"^(?:https?://)?(?:[a-z]{2,3}\.|www\.)?linkedin\.com/in/([A-Za-z0-9\-_%]{3,100})/?(?:[?#].*)?$", re.I)
GITHUB_RE = re.compile(r"^(?:(?:https?://)?(?:www\.)?github\.com/|@)?([A-Za-z0-9](?:[A-Za-z0-9-]{0,38}))/?(?:[?#].*)?$", re.I)


def username_error(name):
    if not isinstance(name, str) or not USERNAME_RE.match(name):
        return "3-30 characters: lowercase letters, numbers and underscores."
    if name in RESERVED_USERNAMES:
        return "That username is reserved."
    if contains_profanity(name.replace("_", " ")):
        return "Please pick a different username."
    return None


def suggest_username(full_name, email):
    base = re.sub(r"[^a-z0-9]+", "_", (full_name or (email or "").split("@")[0]).lower()).strip("_")[:24]
    return base if len(base) >= 3 else (base + "_student")[:24]


def _url(body, key, regex, fmt, errors, label):
    raw = body.get(key)
    if raw in (None, ""):
        return None
    m = regex.match(raw.strip()) if isinstance(raw, str) else None
    if not m:
        errors[key] = f"Use your {label} profile link."
        return None
    return fmt.format(m.group(1))


def validate_profile_update(body, colleges, today=None, directory=None):
    """Partial update: only keys present in body are validated and returned."""
    today = today or date.today()
    if not isinstance(body, dict):
        return None, {"_": "Send a JSON body."}
    row, errors = {}, {}

    if "username" in body:
        name = (body["username"] or "").strip().lower() if isinstance(body["username"], str) else body["username"]
        if (msg := username_error(name)):
            errors["username"] = msg
        row["username"] = name

    if "college" in body or "institution" in body:
        reports.clean_college(body, colleges, row, errors, directory)

    if "branch" in body:
        branch = body.get("branch")
        other = body.get("branch_other").strip() if isinstance(body.get("branch_other"), str) else ""
        if branch == "other":
            if not 2 <= len(other) <= 30:
                errors["branch"] = "Type your branch (2-30 characters)."
            elif contains_profanity(other):
                errors["branch"] = "Please use your real branch."
            row["branch"] = other
        elif branch in BRANCHES or not branch:
            row["branch"] = branch or None
        else:
            errors["branch"] = "Pick a branch from the list, or Other."

    if "grad_year" in body:
        gy = body["grad_year"]
        if gy in (None, ""):
            row["grad_year"] = None
        else:
            try:
                gy = int(gy)
                if not 2000 <= gy <= today.year + 6:
                    raise ValueError
                row["grad_year"] = gy
            except (TypeError, ValueError):
                errors["grad_year"] = f"Graduation year must be between 2000 and {today.year + 6}."

    if "linkedin_url" in body:
        row["linkedin_url"] = _url(body, "linkedin_url", LINKEDIN_RE, "https://www.linkedin.com/in/{}", errors, "LinkedIn")
    if "github_url" in body:
        row["github_url"] = _url(body, "github_url", GITHUB_RE, "https://github.com/{}", errors, "GitHub")

    for flag in PRIVACY_FLAGS:
        if flag in body:
            if isinstance(body[flag], bool):
                row[flag] = body[flag]
            else:
                errors[flag] = "Must be true or false."

    if not row and not errors:
        errors["_"] = "Nothing to update."
    return (None if errors else row), errors


def validate_paper(body, venue_ids, today=None):
    """Return (row, errors). Title may be empty when a DOI is given; Crossref can fill it in."""
    today = today or date.today()
    if not isinstance(body, dict):
        return None, {"_": "Send a JSON body."}
    row, errors = {}, {}

    title = re.sub(r"\s+", " ", body.get("title") or "").strip() if isinstance(body.get("title"), str) else ""
    if title and not 3 <= len(title) <= 300:
        errors["title"] = "Title must be 3-300 characters."
    elif title and contains_profanity(title):
        errors["title"] = "Please use the paper's real title."
    row["title"] = title or None

    reports.clean_venue(body, venue_ids, row, errors)
    try:
        year = int(body.get("year"))
        if not 2000 <= year <= today.year + 1:  # "to appear" papers can be next year's volume
            raise ValueError
        row["year"] = year
    except (TypeError, ValueError):
        errors["year"] = f"Year must be between 2000 and {today.year + 1}."
    if body.get("outcome") in reports.OUTCOMES:
        row["outcome"] = body["outcome"]
    else:
        errors["outcome"] = "Choose accepted, rejected or withdrawn."
    try:
        row.update({k: v for k, v in reports.parse_link(body.get("link")).items() if k in ("link", "doi")})
    except reports.LinkError as exc:
        errors["link"] = str(exc)

    if not errors and not row["title"] and not row.get("doi"):
        errors["title"] = "Add the paper's title (or a DOI and we'll fill it in)."
    return (None if errors else row), errors


def verify_paper(row, full_name, http=None):
    """Set verification/verified and fill a missing title from Crossref. Returns the row."""
    work = reports.crossref_work(row.get("doi"), **({"http": http} if http else {}))
    if work is None:
        row["verification"] = reports.SELF_REPORTED
    else:
        row["verification"] = (reports.VERIFIED_AUTHOR if is_author(full_name, work.get("author"))
                               else reports.DOI_FOUND)
        if not row.get("title"):
            titles = work.get("title") or []
            if titles and isinstance(titles[0], str):
                row["title"] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", titles[0])).strip()[:300] or None
    row["verified"] = row["verification"] == reports.VERIFIED_AUTHOR
    return row


def public_paper(p, venue_by_id):
    venue = venue_by_id.get(p.get("venue_id")) or {}
    return {
        "id": p["id"], "title": p["title"], "year": p["year"], "outcome": p["outcome"],
        "venue_id": p.get("venue_id"), "venue_name": venue.get("name") or p.get("venue_other"),
        "doi": p.get("doi"), "link": p.get("link"),
        "verification": p.get("verification") or reports.SELF_REPORTED,
    }


def sort_papers(papers):
    """Newest year first; within a year accepted, then Verified author, then newest added."""
    return sorted(papers, key=lambda p: (-p["year"], p["outcome"] != "accepted",
                                         p.get("verification") != reports.VERIFIED_AUTHOR, -p["id"]))


def public_profile(profile, papers, venue_by_id):
    """What anyone may see. Privacy flags are applied here, on the server."""
    shown = [p for p in papers if not (profile.get("hide_rejected") and p["outcome"] == "rejected")]
    shown = sort_papers(shown)
    out = [public_paper(p, venue_by_id) for p in shown]
    return {
        "username": profile["username"],
        "full_name": profile.get("full_name"),
        "avatar_url": profile.get("avatar_url"),
        "college": None if profile.get("hide_college") else profile.get("college"),
        "college_country": None if profile.get("hide_college") else profile.get("college_country"),
        "branch": profile.get("branch"),
        "grad_year": profile.get("grad_year"),
        "linkedin_url": profile.get("linkedin_url"),
        "github_url": profile.get("github_url"),
        "papers": out,
        "counts": {
            "papers": len(out),
            "accepted": sum(1 for p in out if p["outcome"] == "accepted"),
            "verified": sum(1 for p in out if p["verification"] == reports.VERIFIED_AUTHOR),
        },
    }
