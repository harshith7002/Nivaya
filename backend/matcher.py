"""Keyword → venue matching against the local dataset. No LLM involved."""
import json
import re
from datetime import date

import config
import fx

STOPWORDS = {
    "a", "an", "the", "of", "for", "and", "in", "on", "to", "with", "using", "based",
    "via", "by", "system", "systems", "approach", "method", "methods", "model", "models",
    "analysis", "novel", "study", "application", "applications", "technique", "techniques",
}

FIELD_ALIASES = {
    "CS": {"CS", "IT"},
    "IT": {"CS", "IT"},
    "ECE": {"ECE", "EEE"},
    "EEE": {"EEE", "ECE"},
    "Mech": {"Mech"},
    "Civil": {"Civil"},
    "Other": None,  # no field filter
}

MAX_RESULTS = 8
MIN_RESULTS = 5
MIN_SCORE = 12


def _stem(tok):
    """Plural-only stemmer, so 'images'/'image' and 'networks'/'network' match."""
    if len(tok) <= 4 or tok.endswith(("ss", "us", "is")):
        return tok
    if tok.endswith("ies"):
        return tok[:-3] + "y"
    if tok.endswith(("sses", "xes", "zes", "ches", "shes")):
        return tok[:-2]
    if tok.endswith("s"):
        return tok[:-1]
    return tok


def tokens(text):
    raw = re.split(r"[^a-z0-9]+", text.lower())
    return [_stem(t) for t in raw if t and t not in STOPWORDS]


def norm_phrase(text):
    return " ".join(tokens(text))


def load_venues(path=None):
    path = path or (config.DATA_DIR / "venues.json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)["venues"]


def _keyword_score(kw, topic_phrases, topic_tokens, hit_topics=None):
    """1.0 for a phrase hit, partial credit for token overlap, 0 otherwise.
    Phrase-matched topic indexes are added to hit_topics."""
    p = norm_phrase(kw)
    if not p:
        return 0.0
    phrase_hit = False
    for i, tp in enumerate(topic_phrases):
        if p == tp or f" {p} " in f" {tp} " or f" {tp} " in f" {p} ":
            phrase_hit = True
            if hit_topics is not None:
                hit_topics.add(i)
    if phrase_hit:
        return 1.0
    kw_toks = set(p.split())
    overlap = kw_toks & topic_tokens
    return 0.6 * len(overlap) / len(kw_toks) if overlap else 0.0


def _field_ok(venue, field):
    allowed = FIELD_ALIASES.get(field)
    if allowed is None:
        return True
    vf = set(venue.get("fields", []))
    return "All" in vf or bool(vf & allowed)


def budget_limit_usd(budget, rates):
    """Budget as a USD ceiling: None = any, 0 = free only.

    Accepts the original keys ("free", "5k" = ₹5,000, "any") or {"max": amount, "currency": code}."""
    if isinstance(budget, dict):
        return fx.to_usd(budget["max"], budget["currency"], rates)
    inr = config.BUDGETS.get(budget)
    return None if inr is None else fx.to_usd(inr, "INR", rates)


def _budget(venue, limit, rates):
    """Return (allowed, multiplier, note). limit is a USD ceiling (None = any budget)."""
    fee_model = venue.get("fee_model", "unknown")
    apc = fx.venue_fee_usd(venue, rates)
    if limit is None:  # any budget
        return True, 1.0, None
    if fee_model == "free" or apc == 0:
        return True, 1.0, None
    if apc is not None and apc > limit + 1e-9:
        return False, 0, None
    if fee_model == "apc" and apc is None:
        return False, 0, None  # open-access charges here are well above the limit
    if fee_model == "registration":
        return True, 0.75, "Conferences charge a registration fee (amount varies); check the site"
    return True, 0.85, "Fees not listed; check the site"


def _timeline(venue, months, today=None):
    """Return (multiplier, note)."""
    today = today or date.today()
    mult, note = 1.0, None
    if venue.get("type") == "journal":
        if months == 1:
            mult, note = 0.55, "Journal reviews usually take 3+ months; tight for a 1-month deadline"
        elif months == 3:
            mult, note = 0.85, "Journal review can exceed 3 months"
    window = {((today.month - 1 + i) % 12) + 1 for i in range(months + 1)}
    typical = venue.get("typical_deadline_months") or []
    if typical:
        if set(typical) & window:
            mult *= 1.1
        else:
            mult *= 0.8
            note = note or "Usual deadline falls outside your timeline"
    return mult, note


def match_venues(extraction, field, budget, timeline_months, venues=None, today=None, rates=None,
                 popular_in=None):
    """popular_in: an ISO country code ("IN") to keep only venues popular with students there."""
    venues = venues if venues is not None else load_venues()
    rates = rates or fx.load_rates()["rates"]
    limit = budget_limit_usd(budget, rates)
    keywords = extraction["keywords"]
    domain_terms = [extraction["domain"]] + list(extraction.get("subdomains", []))
    # Students' keywords rarely all appear in a CFP; ~60% coverage counts as a full match.
    denom = 0.6 * len(keywords) + 1.5

    scored = []
    for v in venues:
        if not _field_ok(v, field):
            continue
        if popular_in and popular_in not in v.get("popular_in", []):
            continue
        ok, budget_mult, budget_note = _budget(v, limit, rates)
        if not ok:
            continue

        topic_phrases = [norm_phrase(t) for t in v.get("topics", [])]
        topic_tokens = set(" ".join(topic_phrases).split())

        matched, raw, hit_topics = [], 0.0, set()
        for kw in keywords:
            s = _keyword_score(kw, topic_phrases, topic_tokens, hit_topics)
            if s > 0:
                raw += s
                if s >= 0.6:
                    matched.append(kw)
        domain_hit = max((_keyword_score(d, topic_phrases, topic_tokens, hit_topics) for d in domain_terms), default=0)
        raw += 1.5 * domain_hit
        if raw == 0:
            continue

        coverage = min(1.0, raw / denom)
        # Focus: share of the venue's own topics that this idea hits. Favours specialist
        # venues over catch-all ones with the same coverage.
        focus = min(1.0, 2 * len(hit_topics) / max(1, len(topic_phrases)))
        relevance = 0.75 * coverage + 0.25 * focus
        time_mult, time_note = _timeline(v, timeline_months, today)
        score = round(min(1.0, relevance * budget_mult * time_mult) * 100)
        notes = [n for n in (budget_note, time_note) if n]
        scored.append((score, v, matched, notes))

    scored.sort(key=lambda x: (-x[0], not x[1].get("verified"), len(x[1].get("topics", [])), x[1]["name"]))
    top = [s for s in scored if s[0] >= MIN_SCORE][:MAX_RESULTS]
    if len(top) < MIN_RESULTS:
        top = scored[:MIN_RESULTS]
    return [
        {"venue": v, "match_score": score, "matched_keywords": matched, "fit_notes": notes}
        for score, v, matched, notes in top
    ]


def deadline_label(venue):
    if venue.get("type") == "journal":
        return "Rolling submissions"
    months = venue.get("typical_deadline_months") or []
    if not months:
        return "Check site"
    names = [date(2000, m, 1).strftime("%b") for m in sorted(months)]
    return "Usually " + "/".join(names) + " (check site for this year)"
