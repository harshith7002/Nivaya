import logging
import re

from flask import Flask, g, jsonify, request
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

import auth
import config
import db
import llm
import matcher
import risk
from ratelimit import RateLimiter

log = logging.getLogger("nivaya")
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,}$")


def create_app(venues=None, watchlist=None, rate_limit=None, store=None):
    app = Flask(__name__)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)  # Render sits behind one proxy
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    CORS(app, resources={r"/api/*": {"origins": config.ALLOWED_ORIGINS}})

    venues = venues if venues is not None else matcher.load_venues()
    watchlist = watchlist if watchlist is not None else risk.load_watchlist()
    limit = rate_limit or config.RATE_LIMIT_PER_HOUR
    analyze_limiter = RateLimiter(limit)
    waitlist_limiter = RateLimiter(5)
    me_limiter = RateLimiter(120)
    store = store or db.make_store()

    def err(msg, status, **extra):
        return jsonify({"error": msg, **extra}), status

    @app.get("/api/health")
    def health():
        return jsonify({
            "status": "ok",
            "venues": len(venues),
            "llm_configured": bool(config.groq_keys()) or config.FAKE_LLM,
            "storage": store.kind,
            "auth_configured": bool(config.SUPABASE_URL),
        })

    @app.get("/api/me")
    @auth.require_auth
    def me():
        ok, retry = me_limiter.hit(request.remote_addr or "unknown")
        if not ok:
            return err("Too many requests. Try again later.", 429, retry_after=retry)
        try:
            profile = store.ensure_profile(g.user)
        except db.StoreError as exc:
            log.error("profile load failed: %s", exc)
            return err("Couldn't load your profile. Try again shortly.", 503)
        return jsonify({"profile": profile})

    @app.post("/api/analyze")
    def analyze():
        ok, retry = analyze_limiter.hit(request.remote_addr or "unknown")
        if not ok:
            return err(f"Rate limit reached ({limit} analyses per hour). Try again later.", 429, retry_after=retry)

        body = request.get_json(silent=True)
        if not isinstance(body, dict):
            return err("Send a JSON body.", 400)
        idea = (body.get("idea") or "").strip() if isinstance(body.get("idea"), str) else ""
        field = body.get("field")
        budget = body.get("budget")
        timeline = body.get("timeline_months")

        errors = {}
        if not (config.IDEA_MIN <= len(idea) <= config.IDEA_MAX):
            errors["idea"] = f"Idea must be {config.IDEA_MIN}-{config.IDEA_MAX} characters (got {len(idea)})."
        if field not in config.FIELDS:
            errors["field"] = f"Field must be one of {config.FIELDS}."
        if budget not in config.BUDGETS:
            errors["budget"] = f"Budget must be one of {list(config.BUDGETS)}."
        if timeline not in config.TIMELINES:
            errors["timeline_months"] = f"Timeline must be one of {config.TIMELINES}."
        if errors:
            return err("Invalid input.", 400, fields=errors)

        try:
            extraction = llm.extract_keywords(idea, field)
        except llm.LLMError as exc:
            if "model not found" in str(exc):
                log.error("Groq model not found: %s", exc)
            else:
                log.warning("keyword extraction failed: %s", exc)
            return err("Our AI service is busy. Please try again in a minute.", 503)

        matches = matcher.match_venues(extraction, field, budget, timeline, venues=venues)
        venue_out = []
        for m in matches:
            v = m["venue"]
            venue_out.append({
                "id": v["id"],
                "name": v["name"],
                "type": v["type"],
                "publisher": v["publisher"],
                "indexing": v.get("indexing", []),
                "deadline": matcher.deadline_label(v),
                "fees": _fee_label(v),
                "url": v.get("url"),
                "url_kind": v.get("url_kind", "official"),
                "notes": v.get("notes", ""),
                "selectivity": v.get("selectivity", "realistic"),
                "match_score": m["match_score"],
                "matched_keywords": m["matched_keywords"],
                "fit_notes": m["fit_notes"],
                "risk": risk.assess(v, watchlist),
            })

        try:
            outline = llm.generate_outline(idea, field, extraction)
            outline_md = llm.outline_to_markdown(outline, extraction)
        except llm.LLMError as exc:
            log.warning("outline failed: %s", exc)
            outline, outline_md = None, None

        return jsonify({
            "domain": extraction["domain"],
            "subdomains": extraction["subdomains"],
            "keywords": extraction["keywords"],
            "venues": venue_out,
            "outline": outline,
            "outline_markdown": outline_md,
            "disclaimer": risk.DISCLAIMER,
        })

    @app.post("/api/waitlist")
    def waitlist():
        ok, retry = waitlist_limiter.hit(request.remote_addr or "unknown")
        if not ok:
            return err("Too many attempts. Try again later.", 429, retry_after=retry)
        body = request.get_json(silent=True) or {}
        email = (body.get("email") or "").strip().lower() if isinstance(body.get("email"), str) else ""
        if len(email) > 254 or not EMAIL_RE.match(email):
            return err("Enter a valid email address.", 400)
        try:
            added = store.add_waitlist(email)
        except db.StoreError as exc:
            log.error("waitlist insert failed: %s", exc)
            return err("Couldn't save your email right now. Please try again.", 503)
        return jsonify({"ok": True, "already": not added})

    @app.errorhandler(413)
    def too_large(_):
        return err("Request too large.", 413)

    @app.errorhandler(404)
    def not_found(_):
        return err("Not found.", 404)

    return app


def _fee_label(v):
    apc, model = v.get("apc_inr"), v.get("fee_model")
    if model == "free" or apc == 0:
        return "No charge (subscription route)"
    if isinstance(apc, (int, float)):
        return f"~₹{int(apc):,} APC (approx., check site)"
    if model == "registration":
        return "Registration fee (check site)"
    if model == "apc":
        return "Open-access APC (check site)"
    return "Check site"


app = create_app()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    app.run(host="127.0.0.1", port=5000, debug=True)
