"""STUB (not used in v1): ingest call-for-papers deadlines from WikiCFP.

Plan:
  1. Check robots.txt with urllib.robotparser before every path; skip anything disallowed.
  2. Fetch at most one page every few seconds, with an identifying User-Agent.
  3. For each venue in data/venues.json, search WikiCFP by acronym, parse the
     submission deadline, and write it to data/cfp_deadlines.json (a separate file,
     so venues.json stays hand-curated). Never overwrite a venue's data automatically.
  4. A human reviews the diff before anything is merged.

Run (later):  python scripts/fetch_wikicfp.py --dry-run
"""
import argparse
import json
import sys
import time
import urllib.robotparser
from pathlib import Path

BASE = "http://www.wikicfp.com"
USER_AGENT = "NivayaCFPBot/0.1 (+https://nivaya.xyz)"
DELAY_SECONDS = 5
DATA = Path(__file__).resolve().parent.parent / "data"


def robots():
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(BASE + "/robots.txt")
    rp.read()
    return rp


def allowed(rp, url):
    return rp.can_fetch(USER_AGENT, url)


def search_url(acronym):
    return f"{BASE}/cfp/servlet/tool.search?q={acronym}&year=f"


def parse_deadline(html):
    """TODO: parse the 'Submission Deadline' cell from a WikiCFP event page."""
    raise NotImplementedError


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true", help="only list URLs that would be fetched")
    args = ap.parse_args()

    venues = json.loads((DATA / "venues.json").read_text(encoding="utf-8"))["venues"]
    conferences = [v for v in venues if v["type"] == "conference"]
    rp = robots()
    for v in conferences:
        acronym = v["name"].split("(")[-1].rstrip(")") if "(" in v["name"] else v["id"]
        url = search_url(acronym)
        if not allowed(rp, url):
            print(f"skip (robots.txt): {url}")
            continue
        if args.dry_run:
            print(f"would fetch: {url}")
            continue
        print("Fetching is not implemented in v1.", file=sys.stderr)
        return 1
        time.sleep(DELAY_SECONDS)  # noqa: unreachable until implemented
    return 0


if __name__ == "__main__":
    sys.exit(main())
