"""Rule-based risk signals for a venue. Output is advisory, never a verdict."""
import json
import re
from urllib.parse import urlparse

import config

DISCLAIMER = "Risk signals only, not a legal verdict. Verify on the official site before submitting."

KNOWN_PUBLISHERS = [
    "IEEE", "Springer", "Springer Nature", "Nature Portfolio", "Elsevier", "ACM",
    "Taylor & Francis", "Wiley", "IET", "IOP Publishing", "AIP Publishing", "SAGE",
    "Indian Academy of Sciences", "PeerJ", "DESIDOC", "Current Science Association",
]

HIGH_FEE_NO_INDEX_INR = 15000
FAST_ACCEPT_DAYS = 7


INDEX_NAMES = {"IEEE": "IEEE Xplore", "WoS": "Web of Science"}


def _and_list(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]

def load_watchlist(path=None):
    path = path or (config.DATA_DIR / "watchlist.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _known_publisher(publisher):
    p = (publisher or "").lower()
    return any(k.lower() in p for k in KNOWN_PUBLISHERS)


def _host(url):
    try:
        host = urlparse(url or "").hostname or ""
    except ValueError:
        return ""
    return host.lower().removeprefix("www.")


def assess(venue, watchlist):
    """Return {"level": green|yellow|red, "reasons": [...], "disclaimer": str}."""
    red, yellow, green = [], [], []
    publisher = venue.get("publisher") or ""
    text = " ".join(str(venue.get(k) or "") for k in ("name", "notes", "claims"))
    indexing = [i for i in venue.get("indexing", []) if i and i.lower() != "none"]

    # --- red signals ---
    for entry in watchlist.get("publishers", []):
        names = [entry.get("name", "")] + entry.get("aliases", [])
        if any(n and n.lower() in publisher.lower() for n in names):
            red.append(f"Publisher appears on our predatory watchlist ({entry.get('name')})")
            break

    host = _host(venue.get("url"))
    for d in watchlist.get("domains", []):
        d = d.lower().removeprefix("www.")
        if host and (host == d or host.endswith("." + d)):
            red.append(f"Website domain {host} is on our watchlist")
            break

    for pat in watchlist.get("text_patterns", []):
        if re.search(pat["pattern"], text, flags=re.IGNORECASE):
            red.append(pat["reason"])

    for provider in watchlist.get("fake_metric_providers", []):
        if provider.lower() in text.lower():
            red.append(f"Advertises a metric from '{provider}', which is not a recognised impact factor")

    days = venue.get("acceptance_days")
    if isinstance(days, (int, float)) and days <= FAST_ACCEPT_DAYS:
        red.append(f"Promises a decision within {int(days)} days; real peer review takes weeks")

    apc = venue.get("apc_inr")
    if not indexing and isinstance(apc, (int, float)) and apc >= HIGH_FEE_NO_INDEX_INR:
        red.append(f"High fee (about ₹{int(apc):,}) with no verified indexing")

    # --- yellow signals ---
    if not venue.get("verified"):
        yellow.append("Details not yet verified by Nivaya")
    if not indexing:
        yellow.append("No indexing listed (Scopus/WoS/IEEE Xplore etc.)")
    if not _known_publisher(publisher):
        yellow.append(f"Publisher '{publisher or 'unknown'}' is not on our known-publisher list")
    if not venue.get("url"):
        yellow.append("We don't have an official website on record for it.")
    if venue.get("url_kind") == "search":
        yellow.append("Our link shows past editions. Find this year's call for papers before submitting.")

    # --- green signals ---
    if _known_publisher(publisher):
        green.append(f"Published by {publisher}, a publisher we recognise.")
    if indexing and venue.get("verified"):
        green.append("Indexed in " + _and_list(INDEX_NAMES.get(i, i) for i in indexing) + ".")

    if red:
        level, reasons = "red", red + yellow
    elif yellow and not (venue.get("verified") and indexing and _known_publisher(publisher)):
        level, reasons = "yellow", yellow + green
    else:
        level, reasons = "green", green + yellow

    return {"level": level, "reasons": reasons, "disclaimer": DISCLAIMER}
