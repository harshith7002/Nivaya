# Nivaya

Nivaya ([nivaya.xyz](https://nivaya.xyz)) is a paper-publication copilot for Indian B.Tech and M.Tech students. You paste a project idea and get back:

- 5–8 matching conferences and journals, each with a risk badge and the reasons behind it.
- An IMRaD paper outline.
- Google Scholar queries for your literature review.

```
frontend/   React + Vite + Tailwind  → Cloudflare Workers
backend/    Flask (Python 3.11)       → Render
  data/venues.json     curated venue list (edit by hand)
  data/watchlist.json  predatory publishers/domains/patterns (edit by hand)
  scripts/fetch_wikicfp.py  CFP-deadline ingestion stub (not used in v1)
render.yaml
```

## How it works

1. `POST /api/analyze` validates the input. The idea must be 50–1500 characters, and field, budget and timeline must each be one of the allowed values.
2. **The LLM is only used to extract keywords.** Groq (`openai/gpt-oss-20b` by default) returns strict JSON with `domain`, `subdomains` and `keywords`. That output is checked against a schema and retried once if it doesn't match.
3. **Matching uses only local data** (`matcher.py`):
   - Keywords are matched against each venue's `topics` as phrases and as tokens.
   - Venues are filtered by field and by budget.
   - The score is adjusted for your timeline.
   - Specialist venues beat catch-all ones when coverage is equal.
4. **Risk badges** come from rules in `risk.py`. Every rule that fires adds a reason.
   - **Red**: watchlist publisher or domain, guaranteed or fast-acceptance claims, fake-metric providers, or a high fee with no indexing.
   - **Yellow**: unverified details, missing indexing, unknown publisher, or a link that only shows past editions.
   - **Green**: verified, indexed and from a known publisher.
5. A second LLM call (`openai/gpt-oss-120b` by default) writes the outline and the 5 Scholar queries.

Other endpoints: `GET /api/health` and `POST /api/waitlist` (stores emails in SQLite). `/api/analyze` is rate-limited to 10 requests per hour per IP. CORS allows only `nivaya.xyz`, `www.nivaya.xyz`, `localhost:5173` and anything in `ALLOWED_ORIGINS`.

## Run locally (Git Bash)

You need Python 3.11+ and Node 20+. Use two terminals.

**Backend (terminal 1)**

```bash
cd backend && python -m venv .venv && source .venv/Scripts/activate && pip install -r requirements.txt
```
```bash
cp .env.example .env    # then put your real key(s) in GROQ_API_KEYS
```
```bash
python app.py           # http://127.0.0.1:5000/api/health
```

If you don't have a Groq key yet, run `FAKE_LLM=1 python app.py` to get placeholder keywords and outline instead.

Tests: `python -m pytest -q`

**Frontend (terminal 2)**

```bash
cd frontend && npm install && npm run dev   # http://localhost:5173
```

In dev, Vite proxies `/api` to `127.0.0.1:5000`, so you don't need any frontend env vars.

## Deploy

### Backend on Render

1. Push this repo to GitHub.
2. In Render, go to **New → Blueprint**, pick the repo, and it will read `render.yaml`.
3. Set `GROQ_API_KEYS` in the service's **Environment** tab.
4. Once your Workers URL is known, set `ALLOWED_ORIGINS` to it, comma-separated with any others.
5. Check `https://<service>.onrender.com/api/health`.

Limitations on the free plan:
- The service sleeps when idle. The first request after a sleep can take about 50 s, and the UI tells users this.
- The disk is wiped on each redeploy and restart, so **waitlist emails in `/tmp/nivaya.db` are not durable**. Before you rely on the waitlist, either add a Render persistent disk (paid) and set `DB_PATH=/var/data/nivaya.db`, or move it to a hosted database.

### Frontend on Cloudflare Workers

1. In Cloudflare, go to **Workers & Pages → Create → Workers → Connect to Git** (or deploy from `frontend/` with `npx wrangler deploy`) and pick the repo.
2. Use these build settings:
   - Root directory: `frontend`
   - Build command: `npm run build`
   - Deploy command: `npx wrangler deploy`
   - Environment variables: `VITE_API_URL=https://<service>.onrender.com` and `NODE_VERSION=20`
3. Under **Settings → Domains & Routes**, add `nivaya.xyz` and `www.nivaya.xyz`.

`wrangler.jsonc` configures static assets (`./dist`) with `not_found_handling: "single-page-application"` so that `/app` works on refresh.

## Editing the data

- **venues.json**:
  - Set `verified: true` only after you've checked the publisher and indexing yourself.
  - Leave `typical_deadline_months: []` unless you've confirmed it. The UI then shows "Check site".
  - `apc_inr`: `0` means a free route exists, `null` means unknown, and a number is approximate.
  - `url_kind: "search"` means the link lists past editions rather than this year's call for papers.
- **watchlist.json**: add publishers, domains, regex `text_patterns` or `fake_metric_providers`, each with a `source`. A match turns the badge red with that reason.

Badges are risk signals, not legal verdicts. All copy should keep the line "verify on the official site".
