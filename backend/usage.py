"""First-party usage stats: one anonymous event per venue search.

Stored: time, country (Cloudflare's CF-IPCountry header), signed in yes/no, browser family, success.
Not stored: IP address, full user agent, user id, abstract. Admins and bots/headless browsers are skipped.
"""
import logging
import re
import threading

import countries

log = logging.getLogger("nivaya.usage")

# Automated clients we never count. Chrome/79 is what many scrapers and old headless setups report.
BOT_RE = re.compile(
    r"HeadlessChrome|Chrome/79\.|python-requests|python-urllib|aiohttp|httpx|curl/|wget|Go-http-client|"
    r"node-fetch|axios|okhttp|Java/|libwww|Scrapy|PhantomJS|Puppeteer|Playwright|Selenium|Lighthouse|"
    r"(?<![a-z])bot\b|[a-z]bot/|crawler|spider|slurp|facebookexternalhit",
    re.IGNORECASE,
)

# Order matters: Edge, Opera and Samsung Internet also say "Chrome"; Chrome also says "Safari".
FAMILIES = [
    ("Edge", re.compile(r"Edg(e|A|iOS)?/")),
    ("Opera", re.compile(r"OPR/|Opera")),
    ("Samsung Internet", re.compile(r"SamsungBrowser/")),
    ("Firefox", re.compile(r"Firefox/|FxiOS/")),
    ("Chrome", re.compile(r"Chrome/|CriOS/")),
    ("Safari", re.compile(r"Safari/")),
]


def is_bot(user_agent):
    ua = (user_agent or "").strip()
    return not ua or bool(BOT_RE.search(ua))


def ua_family(user_agent):
    ua = user_agent or ""
    for name, pattern in FAMILIES:
        if pattern.search(ua):
            return name
    return "Other"


def country_from(headers):
    """CF-IPCountry -> 'IN'. Cloudflare sends XX (unknown) and T1 (Tor); those become None."""
    return countries.clean(headers.get("CF-IPCountry"))


_HEADER = object()


def build_event(headers, signed_in, ok=True, country=_HEADER):
    """The row to log, or None when the request comes from a bot. country: already resolved (proxy.client_country)."""
    agent = headers.get("User-Agent", "")
    if is_bot(agent):
        return None
    if country is _HEADER:
        country = country_from(headers)
    return {"event": "analyze", "country": countries.clean(country), "signed_in": bool(signed_in),
            "ua_family": ua_family(agent), "ok": bool(ok)}


def record(store, event, background=True):
    """Write the event without slowing or failing the request."""
    if not event:
        return

    def write():
        try:
            store.add_usage_event(event)
        except Exception as exc:  # noqa: BLE001 - stats must never break a search
            log.warning("usage event not saved: %s", exc)

    if background:
        threading.Thread(target=write, daemon=True).start()
    else:
        write()
