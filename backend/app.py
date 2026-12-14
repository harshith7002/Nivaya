import logging
import re
import time
from datetime import date, datetime, timedelta, timezone

from flask import Flask, Response, g, jsonify, request
from flask_cors import CORS
from werkzeug.middleware.proxy_fix import ProxyFix

import auth
import explore
import config
import db
import llm
import matcher
import og
import profiles
import reports
import countries
import fx
import institutions
import issn
import risk
import usage
import proxy
from ratelimit import RateLimiter

STATS_TTL_SECONDS = 300
VENUE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,80}$")

log = logging.getLogger("nivaya")
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,}$")


def create_app(venues=None, watchlist=None, rate_limit=None, store=None, colleges=None, clock=time.monotonic,
               issn_checker=None, ror=None, usage_background=True):
    app = Flask(__name__)
    # Render sits behind one proxy (ProxyFix). Inside that, requests signed by our Cloudflare Worker may
    # carry the visitor's real IP and country (proxy.TrustedProxy).
    app.wsgi_app = ProxyFix(proxy.TrustedProxy(app.wsgi_app, config.PROXY_SECRET), x_for=1)
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024
    CORS(app, resources={r"/api/*": {"origins": config.ALLOWED_ORIGINS}})

    venues = venues if venues is not None else matcher.load_venues()
    watchlist = watchlist if watchlist is not None else risk.load_watchlist()
    fx_data = fx.load_rates()
    rates = fx_data["rates"]
    if issn_checker is None and config.ISSN_LOOKUPS:
        issn_checker = issn.IssnChecker(cache_path=config.ISSN_CACHE_PATH)
        issn_checker.warm(venues)  # background thread; requests only ever read the cache
    ror = ror or institutions.RorDirectory(enabled=config.ROR_LOOKUPS)
    institution_limiter = RateLimiter(300)  # searches per IP per hour (typing is debounced client-side)
    limit = rate_limit or config.RATE_LIMIT_PER_HOUR
    analyze_limiter = RateLimiter(limit)
    waitlist_limiter = RateLimiter(5)
    me_limiter = RateLimiter(120)
    report_user_limiter = RateLimiter(5)    # per signed-in user, per hour
    report_ip_limiter = RateLimiter(10)     # per IP, per hour
    stats_limiter = RateLimiter(300)
    admin_limiter = RateLimiter(600)
    store = store or db.make_store()
    colleges = colleges if colleges is not None else reports.load_colleges()
    college_set = set(colleges)
    venue_by_id = {v["id"]: v for v in venues}
    stats_cache = {}  # venue_id -> (expires_at, stats)
    profile_limiter = RateLimiter(600)      # per IP; the Cloudflare worker shares a few IPs
    explore_limiter = RateLimiter(600)
    feed_cache = {}  # cache key -> (expires_at, payload); cleared whenever papers/profiles change
    og_cache = {}  # username -> (expires_at, png bytes)
    me_write_limiter = RateLimiter(60)      # profile edits per user per hour
    paper_limiter = RateLimiter(20)         # papers added per user per hour

    def err(msg, status, **extra):
        return jsonify({"error": msg, **extra}), status

    @app.get("/api/institutions")
    def institution_search():
        """Search ROR for universities and colleges: ?q=name -> [{ror_id, name, country_code, country, city}]."""
        ok, retry = institution_limiter.hit(request.remote_addr or "unknown")
        if not ok:
            return err("Too many searches. Try again later.", 429, retry_after=retry)
        q = request.args.get("q") or ""
        if len(q.strip()) < 2:
            return jsonify({"institutions": []})
        if len(q) > 100:
            return err("Search is too long.", 400)
        try:
            found = ror.search(q)
        except institutions.LookupUnavailable as exc:
            log.warning("ROR search failed: %s", exc)
            return err("Institution search is unavailable right now. You can type your institution's name instead.",
                       503)
        resp = jsonify({"institutions": found})
        resp.headers["Cache-Control"] = "public, max-age=3600"
        return resp

    @app.get("/api/fx")
    def fx_rates():
        """Approximate exchange rates (per 1 USD) for showing fees in the reader's currency."""
        resp = jsonify(fx_data)
        resp.headers["Cache-Control"] = "public, max-age=86400"
        return resp

    @app.get("/api/health")
    def health():
        return jsonify({
            "status": "ok",
            "venues": len(venues),
            # For the landing page: venues per index, counting only ones whose indexing we've verified.
            "indexed": {
                k: sum(1 for v in venues if v.get("verified") and k in v.get("indexing", []))
                for k in ("Scopus", "WoS")
            },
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

    # ------------------------------------------------------------ profiles (Phase 2)
    def forget_profile(*usernames):
        for u in usernames:
            og_cache.pop(u, None)
        feed_cache.clear()  # feed, leaderboard and venue pages show profile data

    @app.patch("/api/me")
    @auth.require_auth
    def update_me():
        ok, retry = me_write_limiter.hit(f"u:{g.user['sub']}")
        if not ok:
            return err("Too many changes. Try again later.", 429, retry_after=retry)
        fields, errors = profiles.validate_profile_update(request.get_json(silent=True), college_set, directory=ror)
        if errors:
            return err("Please fix the highlighted fields.", 400, fields=errors)
        try:
            before = store.ensure_profile(g.user)
            profile = store.update_profile(g.user["sub"], fields)
        except db.DuplicateError:
            return err("That username is taken.", 409, fields={"username": "That username is taken."})
        except db.StoreError as exc:
            log.error("profile update failed: %s", exc)
            return err("Couldn't save your profile. Try again shortly.", 503)
        forget_profile(before.get("username"), profile.get("username"))
        return jsonify({"profile": profile})

    @app.get("/api/username-available")
    @auth.require_auth
    def username_available():
        ok, retry = me_limiter.hit(f"u:{g.user['sub']}")
        if not ok:
            return err("Too many requests.", 429, retry_after=retry)
        name = (request.args.get("u") or "").strip().lower()
        if (msg := profiles.username_error(name)):
            return jsonify({"available": False, "error": msg})
        try:
            owner = store.get_profile_by_username(name)
        except db.StoreError:
            return err("Couldn't check right now.", 503)
        mine = owner is not None and owner["id"] == g.user["sub"]
        return jsonify({"available": owner is None or mine, "error": None if owner is None or mine
                        else "That username is taken."})

    @app.get("/api/me/papers")
    @auth.require_auth
    def my_papers():
        try:
            papers = store.list_papers(g.user["sub"])
        except db.StoreError:
            return err("Couldn't load your papers.", 503)
        return jsonify({"papers": [{**profiles.public_paper(p, venue_by_id), "venue_other": p.get("venue_other")}
                                   for p in profiles.sort_papers(papers)]})

    @app.post("/api/me/papers")
    @auth.require_auth
    def add_my_paper():
        row, errors = profiles.validate_paper(request.get_json(silent=True), venue_by_id)
        if errors:
            return err("Please fix the highlighted fields.", 400, fields=errors)
        ok, retry = paper_limiter.hit(f"u:{g.user['sub']}")
        if not ok:
            return err("You've added several papers recently. Try again later.", 429, retry_after=retry)
        try:
            profile = store.ensure_profile(g.user)
            if len(store.list_papers(g.user["sub"])) >= profiles.MAX_PAPERS:
                return err(f"You can list up to {profiles.MAX_PAPERS} papers.", 400)
            profiles.verify_paper(row, profile.get("full_name"))  # name from profile, not editable token metadata
            if not row.get("title"):
                return err("Please fix the highlighted fields.", 400,
                           fields={"title": "Crossref has no title for this DOI. Please type it."
                                   if row["verification"] != reports.SELF_REPORTED
                                   else "Crossref doesn't recognise this DOI, so please type the title."})
            saved = store.add_paper({**row, "user_id": g.user["sub"]})
        except db.DuplicateError:
            return err("This DOI is already on your profile.", 409, fields={"link": "Already on your profile."})
        except db.StoreError as exc:
            log.error("paper insert failed: %s", exc)
            return err("Couldn't save the paper. Try again shortly.", 503)
        forget_profile(profile.get("username"))
        return jsonify({"paper": profiles.public_paper(saved, venue_by_id)}), 201

    @app.delete("/api/me/papers/<int:paper_id>")
    @auth.require_auth
    def delete_my_paper(paper_id):
        try:
            deleted = store.delete_paper(g.user["sub"], paper_id)
            profile = store.ensure_profile(g.user)
        except db.StoreError:
            return err("Couldn't delete the paper.", 503)
        if not deleted:
            return err("Paper not found.", 404)
        forget_profile(profile.get("username"))
        return jsonify({"deleted": paper_id})

    def load_public_profile(username, viewer=None):
        """(public dict, raw profile) or (None, None). Private profiles are visible only to their owner."""
        if not profiles.USERNAME_RE.match(username or ""):
            return None, None
        profile = store.get_profile_by_username(username)
        if not profile:
            return None, None
        is_owner = bool(viewer) and viewer.get("sub") == profile["id"]
        if profile.get("is_private") and not is_owner:
            return None, None
        public = profiles.public_profile(profile, store.list_papers(profile["id"]), venue_by_id)
        return public, {**profile, "is_owner": is_owner}

    @app.get("/api/profiles/<username>")
    def get_profile(username):
        ok, retry = profile_limiter.hit(request.remote_addr or "unknown")
        if not ok:
            return err("Too many requests.", 429, retry_after=retry)
        try:
            public, raw = load_public_profile(username.lower(), auth.optional_user())
        except db.StoreError as exc:
            log.error("profile read failed: %s", exc)
            return err("Couldn't load this profile.", 503)
        if not public:
            # Same answer for "no such user" and "private", so private profiles can't be discovered.
            return err("Profile not found.", 404)
        if raw["is_owner"]:
            public["is_owner"], public["is_private"] = True, raw["is_private"]
        return jsonify({"profile": public})

    @app.get("/api/og/default.png")
    def og_default():
        png = og_cache.get("") or og.render_profile(None)
        og_cache[""] = png
        return Response(png, mimetype="image/png", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/api/og/u/<username>.png")
    def og_image(username):
        ok, retry = profile_limiter.hit(request.remote_addr or "unknown")
        if not ok:
            return err("Too many requests.", 429, retry_after=retry)
        username = username.lower()
        now = clock()
        hit = og_cache.get(username)
        if hit and hit[0] > now:
            png = hit[1]
        else:
            try:
                public, _ = load_public_profile(username)
            except db.StoreError:
                public = None  # still return the generic card
            png = og.render_profile(public)
            if len(og_cache) > 500:
                og_cache.clear()
            og_cache[username] = (now + 3600, png)
        return Response(png, mimetype="image/png", headers={"Cache-Control": "public, max-age=3600"})

    # ------------------------------------------------------------ explore (Phase 3)
    def cached(key, ttl, compute):
        now = clock()
        hit = feed_cache.get(key)
        if hit and hit[0] > now:
            return hit[1]
        value = compute()
        if len(feed_cache) > 500:
            feed_cache.clear()
        feed_cache[key] = (now + ttl, value)
        return value

    def explore_guard():
        ok, retry = explore_limiter.hit(request.remote_addr or "unknown")
        return None if ok else err("Too many requests. Try again later.", 429, retry_after=retry)

    @app.get("/api/explore")
    def explore_feed():
        if (denied := explore_guard()):
            return denied
        try:
            filters, page = explore.parse_filters(request.args, venue_by_id)
        except explore.FilterError as exc:
            return err(str(exc), 400, fields={exc.field: str(exc)})
        key = ("feed", page, tuple(sorted((k, str(v)) for k, v in filters.items())))

        def compute():
            rows = store.feed(filters, limit=explore.PAGE_SIZE + 1, offset=(page - 1) * explore.PAGE_SIZE)
            return {"papers": [explore.feed_item(r, venue_by_id) for r in rows[:explore.PAGE_SIZE]],
                    "page": page, "page_size": explore.PAGE_SIZE, "has_more": len(rows) > explore.PAGE_SIZE}
        try:
            return jsonify(cached(key, 60, compute))
        except db.StoreError as exc:
            log.error("feed failed: %s", exc)
            return err("Couldn't load papers right now.", 503)

    @app.get("/api/leaderboard")
    def college_leaderboard():
        if (denied := explore_guard()):
            return denied
        this_year = date.today().year
        try:
            year = int(request.args.get("year") or this_year)
            if not 2000 <= year <= this_year:
                raise ValueError
        except ValueError:
            return err(f"Year must be between 2000 and {this_year}.", 400)

        country = (request.args.get("country") or "").strip()
        code = None
        if country:
            code = countries.clean(country)
            if not code:
                return err("Unknown country code.", 400, fields={"country": "Unknown country code."})

        def compute():
            f = {"year": year, "verified_only": True}
            if code:
                f["country"] = code
            rows = store.feed(f, limit=explore.LEADERBOARD_SCAN)
            return {"year": year, "country": code, "colleges": explore.leaderboard(rows)}
        try:
            return jsonify(cached(("leaderboard", year, code), 600, compute))
        except db.StoreError as exc:
            log.error("leaderboard failed: %s", exc)
            return err("Couldn't load the leaderboard right now.", 503)

    @app.get("/api/venues/<venue_id>")
    def venue_page(venue_id):
        if (denied := explore_guard()):
            return denied
        v = venue_by_id.get(venue_id)
        if not v:
            return err("Venue not found.", 404)

        def compute():
            papers = store.feed({"venue_id": venue_id}, limit=6)
            stats = reports.stats_by_venue(store.reports_for_venues([venue_id]), [venue_id])[venue_id]
            return {"venue": venue_card(v, watchlist, issn_checker=issn_checker), "stats": stats,
                    "papers": [explore.feed_item(r, venue_by_id) for r in papers]}
        try:
            return jsonify(cached(("venue", venue_id), 120, compute))
        except db.StoreError as exc:
            log.error("venue page failed: %s", exc)
            return err("Couldn't load this venue right now.", 503)

    # ------------------------------------------------------------ outcome reports
    @app.get("/api/report-options")
    def report_options():
        opts = sorted(({"id": v["id"], "name": v["name"], "type": v["type"]} for v in venues),
                      key=lambda o: o["name"].lower())
        return jsonify({"venues": opts, "colleges": colleges, "outcomes": list(reports.OUTCOMES),
                        "branches": profiles.BRANCHES,
                        "min_year": 2000, "max_year": date.today().year})

    @app.post("/api/reports")
    @auth.require_auth
    def create_report():
        # Validate first so fixing a typo doesn't use up the rate limit.
        row, errors = reports.validate_report(request.get_json(silent=True), venue_by_id, college_set,
                                              directory=ror, rates=rates)
        if errors:
            return err("Please fix the highlighted fields.", 400, fields=errors)
        for limiter, key in ((report_user_limiter, f"u:{g.user['sub']}"), (report_ip_limiter, request.remote_addr or "?")):
            ok, retry = limiter.hit(key)
            if not ok:
                return err("You've sent several reports recently. Try again later.", 429, retry_after=retry)
        try:
            # Reports reference profiles. Use the profile name (copied from Google at first sign-in,
            # not client-writable) rather than token user_metadata, which users can edit themselves.
            profile = store.ensure_profile(g.user)
            row["user_id"] = g.user["sub"]
            row["verification"] = reports.check_doi(row.get("doi"), profile.get("full_name"))
            row["verified"] = row["verification"] == reports.VERIFIED_AUTHOR
            saved = store.add_report(row)
        except db.DuplicateError:
            return err(f"You've already reported this venue for {row['year']}. "
                       "Email support@nivaya.xyz if you need to change it.", 409)
        except db.StoreError as exc:
            log.error("report insert failed: %s", exc)
            return err("Couldn't save your report right now. Please try again.", 503)

        if saved.get("venue_id"):
            stats_cache.pop(saved["venue_id"], None)
            feed_cache.pop(("venue", saved["venue_id"]), None)
        public = {k: saved.get(k) for k in ("id", "venue_id", "venue_other", "year", "outcome", "verified", "verification")}
        return jsonify({"report": public}), 201

    @app.get("/api/venues/stats")
    def venue_stats():
        ok, retry = stats_limiter.hit(request.remote_addr or "unknown")
        if not ok:
            return err("Too many requests. Try again later.", 429, retry_after=retry)
        ids = [i for i in (request.args.get("ids") or "").split(",") if i][:20]
        ids = list(dict.fromkeys(i for i in ids if VENUE_ID_RE.match(i) and i in venue_by_id))
        now = clock()
        fresh = {i: stats_cache[i][1] for i in ids if i in stats_cache and stats_cache[i][0] > now}
        missing = [i for i in ids if i not in fresh]
        if missing:
            try:
                computed = reports.stats_by_venue(store.reports_for_venues(missing), missing)
            except db.StoreError as exc:
                log.error("stats read failed: %s", exc)
                return err("Stats are unavailable right now.", 503)
            for i, s in computed.items():
                stats_cache[i] = (now + STATS_TTL_SECONDS, s)
            fresh.update(computed)
        return jsonify({"stats": fresh, "min_reports": reports.MIN_REPORTS_FOR_STATS})

    admin_cache = {}  # user id -> (expires_at, is_admin); admins' searches aren't counted

    def is_admin_user(user):
        now = clock()
        hit = admin_cache.get(user["sub"])
        if hit and hit[0] > now:
            return hit[1]
        try:
            admin = bool(store.ensure_profile(user).get("is_admin"))
        except db.StoreError:
            return False
        admin_cache[user["sub"]] = (now + 600, admin)
        return admin

    def log_search(ok):
        """One anonymous usage event per search. Skips admins and bots; never fails the request."""
        user = auth.optional_user() if auth.bearer_token() else None
        if user and is_admin_user(user):
            return
        usage.record(store, usage.build_event(request.headers, signed_in=bool(user), ok=ok,
                                              country=proxy.client_country(request)),
                     background=usage_background)

    @app.get("/api/admin/stats")
    @auth.require_auth
    def admin_stats():
        _, denied = admin_profile()
        if denied:
            return denied
        try:
            days = int(request.args.get("days", 30))
        except ValueError:
            days = 30
        days = min(max(days, 1), 365)
        today = datetime.now(timezone.utc).date()
        first = today - timedelta(days=days - 1)
        since = datetime(first.year, first.month, first.day, tzinfo=timezone.utc)
        try:
            raw = store.usage_stats(since)
        except db.StoreError as exc:
            log.error("usage stats failed: %s", exc)
            return err("Stats are unavailable. Has migration 0005_usage_events.sql been run?", 503)

        def series(rows):
            counts = {str(r["day"])[:10]: int(r["n"]) for r in rows or []}
            return [{"day": (first + timedelta(days=i)).isoformat(), "n": counts.get((first + timedelta(days=i)).isoformat(), 0)}
                    for i in range(days)]
        out = {k: series(raw.get(k)) for k in ("searches", "signups", "reports")}
        countries_ = [{"country": c.get("country"), "n": int(c["n"])} for c in raw.get("countries") or []]
        return jsonify({"days": days, "from": first.isoformat(), "to": today.isoformat(), **out,
                        "totals": {k: sum(d["n"] for d in out[k]) for k in out},
                        "countries": countries_})

    def admin_profile():
        """Return (profile, None) for admins, or (None, error_response)."""
        ok, retry = admin_limiter.hit(f"u:{g.user['sub']}")
        if not ok:
            return None, err("Too many requests.", 429, retry_after=retry)
        try:
            profile = store.ensure_profile(g.user)
        except db.StoreError:
            return None, err("Couldn't check your account. Try again shortly.", 503)
        if not profile.get("is_admin"):
            return None, err("Admins only.", 403)
        return profile, None

    @app.get("/api/admin/reports")
    @auth.require_auth
    def admin_reports():
        _, denied = admin_profile()
        if denied:
            return denied
        try:
            rows = store.admin_list_reports(limit=min(int(request.args.get("limit", 100)), 500))
        except (ValueError, db.StoreError) as exc:
            log.error("admin list failed: %s", exc)
            return err("Couldn't load reports.", 503)
        for r in rows:
            r["venue_name"] = venue_by_id.get(r.get("venue_id"), {}).get("name") or r.get("venue_other")
        return jsonify({"reports": rows})

    @app.patch("/api/admin/reports/<int:report_id>")
    @auth.require_auth
    def admin_hide_report(report_id):
        _, denied = admin_profile()
        if denied:
            return denied
        body = request.get_json(silent=True) or {}
        if not isinstance(body.get("hidden"), bool):
            return err("Send {\"hidden\": true|false}.", 400)
        try:
            row = store.set_report_hidden(report_id, body["hidden"])
        except db.StoreError as exc:
            log.error("hide failed: %s", exc)
            return err("Couldn't update the report.", 503)
        if not row:
            return err("Report not found.", 404)
        if row.get("venue_id"):
            stats_cache.pop(row["venue_id"], None)
            feed_cache.pop(("venue", row["venue_id"]), None)
        log.info("admin %s set report %s hidden=%s", g.user["sub"], report_id, body["hidden"])
        return jsonify({"report": {"id": row["id"], "hidden": row["hidden"]}})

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
        # Budget: "free" / "any" / "5k" (₹5,000, older clients), or a ceiling in the reader's currency:
        # {"max": 60, "currency": "USD"}.
        if isinstance(budget, dict):
            amount, currency = budget.get("max"), budget.get("currency")
            if currency not in fx.CURRENCIES:
                errors["budget"] = f"Currency must be one of {list(fx.CURRENCIES)}."
            elif isinstance(amount, bool) or not isinstance(amount, (int, float)) or not 0 <= amount <= 1e10:
                errors["budget"] = "Budget max must be a number of 0 or more."
            else:
                budget = {"max": float(amount), "currency": currency}
        elif budget not in config.BUDGETS:
            errors["budget"] = f"Budget must be one of {list(config.BUDGETS)} or {{max, currency}}."
        popular_in = body.get("popular_in")
        if popular_in not in (None, "", "IN"):
            errors["popular_in"] = "popular_in can only be 'IN' for now."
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
            log_search(ok=False)
            return err("Too many students are checking right now. Please try again in a minute.", 503)

        matches = matcher.match_venues(extraction, field, budget, timeline, venues=venues, rates=rates,
                                       popular_in=popular_in or None)
        venue_out = [venue_card(m["venue"], watchlist, m, issn_checker=issn_checker) for m in matches]

        try:
            outline = llm.generate_outline(idea, field, extraction)
            outline_md = llm.outline_to_markdown(outline, extraction)
        except llm.LLMError as exc:
            log.warning("outline failed: %s", exc)
            outline, outline_md = None, None

        log_search(ok=True)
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


def venue_card(v, watchlist, match=None, issn_checker=None):
    """The venue JSON the VenueCard component renders. Without a match (venue page) there's no score."""
    return {
        "id": v["id"],
        "name": v["name"],
        "type": v["type"],
        "publisher": v["publisher"],
        "indexing": v.get("indexing", []),
        "deadline": matcher.deadline_label(v),
        "fees": _fee_label(v),
        # Structured fee so the frontend can show it in the reader's currency. Amounts are approximate.
        "fee": {"model": v.get("fee_model", "unknown"), "apc_usd": v.get("apc_usd"), "apc_inr": v.get("apc_inr"),
                "up_to": bool(v.get("apc_upto")), "source": v.get("fee_source"), "checked": v.get("fee_checked")},
        "popular_in": v.get("popular_in", []),
        "url": v.get("url"),
        "url_kind": v.get("url_kind", "official"),
        "notes": v.get("notes", ""),
        "selectivity": v.get("selectivity", "realistic"),
        "match_score": match["match_score"] if match else None,
        "matched_keywords": match["matched_keywords"] if match else [],
        "fit_notes": match["fit_notes"] if match else [],
        "risk": risk.assess(v, watchlist, issn_checker=issn_checker),
    }


def _fee_label(v):
    apc, model = v.get("apc_inr"), v.get("fee_model")
    if model == "free" or apc == 0:
        return "No charge (subscription route)"
    usd = v.get("apc_usd")
    if isinstance(usd, (int, float)):
        if v.get("apc_upto"):
            return f"Up to US${int(usd):,} APC (check site)"
        return f"~US${int(usd):,} APC (approx., check site)"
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
