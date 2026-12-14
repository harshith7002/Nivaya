# Nivaya

Nivaya ([nivaya.xyz](https://nivaya.xyz)) is a paper-publication copilot for Indian B.Tech and M.Tech students. You paste a project idea and get back:

- 5–8 matching conferences and journals, each with a risk badge and the reasons behind it.
- An IMRaD paper outline.
- Google Scholar queries for your literature review.

```
frontend/   React + Vite + Tailwind + shadcn/ui  → Cloudflare Workers
backend/    Flask (Python 3.11)                  → Render
  data/venues.json     curated venue list (edit by hand)
  data/watchlist.json  predatory publishers/domains/patterns (edit by hand)
  auth.py              verifies Supabase sign-in tokens (JWTs)
  db.py                Supabase storage (SQLite fallback for local dev)
  scripts/fetch_wikicfp.py    CFP-deadline ingestion stub (not used yet)
  scripts/migrate_waitlist.py copies old SQLite waitlist emails into Supabase
supabase/migrations/   SQL to run in the Supabase SQL Editor
render.yaml
```

Data lives in **Supabase**, which gives Postgres and Auth on a free plan:

- **Sign-in is Google only.** The browser uses the Supabase publishable (anon) key just to sign in.
- **Every API call goes to Flask.** Flask verifies the user's token and reads and writes the database with the secret (service) key.
- **The browser can't touch the tables directly.** Row Level Security is on for every table and no policies are defined, so the publishable key can't read or write any table even if someone uses it outside the app.

## How it works

1. `POST /api/analyze` validates the input. The idea must be 50–1500 characters, and field, budget and timeline must each be one of the allowed values.
2. **The LLM is only used to extract keywords.** Groq (`openai/gpt-oss-20b` by default) returns strict JSON with `domain`, `subdomains` and `keywords`. That output is checked against a schema and retried once if it doesn't match.
3. **Matching uses only local data** (`matcher.py`):
   - Keywords are matched against each venue's `topics` as phrases and as tokens.
   - Venues are filtered by field and by budget.
   - The score is adjusted for your timeline.
   - Specialist venues beat catch-all ones when coverage is equal.
4. **Risk badges** come from rules in `risk.py`. Every rule that fires adds a reason.
   - **ISSN checks** (`issn.py`): journals in `venues.json` carry `issn`/`eissn`. A wrong ISSN check digit
     (mod 11) is a red flag. Valid ISSNs are looked up in DOAJ and OpenAlex; if the title listed there
     doesn't match, that's a yellow flag. Lookups run in a background thread and are cached for 7 days in
     `ISSN_CACHE_PATH`, so `/api/analyze` never waits on them; a cold cache just means no ISSN signal yet.
     Set `ISSN_LOOKUPS=0` to turn lookups off.
   - **Institutions** come from [ROR](https://ror.org): `/api/institutions?q=` searches it (cached a day) and
     saved picks are re-checked against it. Set `ROR_LOOKUPS=0` to turn this off; people can still type a name
     and country. Old dropdown names are mapped to ROR ids in `data/college_ror.json`
     (`scripts/map_colleges_ror.py`, reviewed by hand).
   - **Currencies**: fees are stored in USD (`apc_usd`) and INR (`apc_inr`); `data/fx.json` holds approximate
     rates for USD, INR, EUR, GBP, IDR, NGN, BDT, LKR and NPR, served at `/api/fx`. Refresh them with
     `python scripts/update_fx.py`.
   - **Red**: watchlist publisher or domain, guaranteed or fast-acceptance claims, fake-metric providers, or a high fee with no indexing.
   - **Yellow**: unverified details, missing indexing, unknown publisher, or a link that only shows past editions.
   - **Green**: verified, indexed and from a known publisher.
5. A second LLM call (`openai/gpt-oss-120b` by default) writes the outline and the 5 Scholar queries.

Other endpoints:
- `GET /api/health` reports `storage: supabase|sqlite` and whether auth is configured.
- `POST /api/waitlist` saves an email.
- `GET /api/me` needs `Authorization: Bearer <Supabase access token>`. It creates your profile on first sign-in and returns it. `/api/analyze` is rate-limited to 10 requests per hour per IP. CORS allows only `nivaya.xyz`, `www.nivaya.xyz`, `localhost:5173` and anything in `ALLOWED_ORIGINS`.

Outcome reports (Phase 1):
- `GET /api/report-options` returns the venue list, colleges (`backend/data/colleges.json`), outcomes and the allowed year range for the form.
- `POST /api/reports` needs sign-in. It takes venue (or `other` + name), year, outcome, review weeks, total fee in ₹, college (or `other` + name), an optional DOI / IEEE Xplore / arXiv link and an optional comment of up to 300 characters.
  - Each user can report once per venue per year. A repeat returns 409.
  - The link must be a DOI, a DOI link on a known publisher, IEEE Xplore or arXiv. Other sites are rejected.
  - Verification has three levels, stored in `outcome_reports.verification`:
    - **Verified author**: the DOI resolves on Crossref (`api.crossref.org/works/{doi}`) and the reporter's name is in its author list.
    - **DOI found**: the DOI exists, but the name doesn't match any author. This counts as not verified.
    - **Self-reported**: everything else (no link, IEEE Xplore or arXiv link, unknown DOI, Crossref down). arXiv DOIs are registered with DataCite, not Crossref, so they stay self-reported.
  - Name matching (`backend/names.py`) is fuzzy. It handles initials (`K. Harshith`, `A.K. Sharma`), swapped given/family names, accents and small spelling differences (`Harshit`/`Harshith`). A shared surname alone never matches. The name used is the one stored in `profiles.full_name` at first Google sign-in, not the token's `user_metadata`, because users can edit that from the browser. A user can still rename their Google account before signing up, so "Verified author" is strong evidence, not proof.
  - Comments can't contain links, and a profanity filter (English + Hinglish, `backend/profanity.py`) blocks abusive ones.
  - Rate limits: 5 reports per hour per user and 10 per hour per IP. Failed validation doesn't count.
- `GET /api/venues/stats?ids=a,b` returns aggregated stats per venue: acceptance rate (accepted ÷ accepted+rejected), median review weeks, median fee, the number of **Verified author** reports (DOI found doesn't count), and "N students from <college> published here" when a college has at least 2 acceptances. Numbers appear only once a venue has 3 visible reports. Stats are cached for 5 minutes, and the cache is cleared when a report is added or hidden. Comments and reporter identity are never included.
- `GET /api/admin/reports` and `PATCH /api/admin/reports/<id>` with `{"hidden": true|false}` are admin-only (`profiles.is_admin`). Hidden reports drop out of the stats straight away, and nothing is deleted. The UI for this is at `/admin`.

Profiles (Phase 2):
- `PATCH /api/me` updates your own profile. You can send just the fields you're changing:
  - `username`: 3-30 characters, `a-z 0-9 _`. Some names are reserved, and a taken name returns 409.
  - `college` (or `other` + `college_other`), `branch` (or `other` + `branch_other`) and `grad_year`.
  - `linkedin_url` and `github_url`. These are normalised to `https://www.linkedin.com/in/…` and `https://github.com/…`, and links to other sites are rejected.
  - `is_private`, `hide_college` and `hide_rejected`.

  Your name and photo always come from Google. The name isn't editable, because it's what we match against paper authors.
- `GET /api/username-available?u=` (signed in) gives a live availability check for the settings page.
- `GET/POST /api/me/papers` and `DELETE /api/me/papers/<id>` manage your own papers.
  - A paper has a title, venue (or other), year, outcome and an optional DOI / IEEE Xplore / arXiv link. Links only, never PDFs.
  - With a DOI, the title can be left empty and is filled in from Crossref.
  - Papers get the same three verification levels as reports.
  - The same DOI can't be listed twice, and a profile can have up to 50 papers.
- `GET /api/profiles/<username>` returns the public profile. Privacy is enforced on the server:
  - `hide_college` removes the college.
  - `hide_rejected` drops rejected papers, and the counts with them.
  - A private profile returns exactly the same 404 as a username that doesn't exist, so private profiles can't be discovered. The only exception is the owner, who sees their own private profile when signed in.
  - Email, user id and admin flag are never included.
- `GET /api/og/u/<username>.png` is a 1200×630 share card drawn with Pillow. It shows name, college (unless hidden), branch, year, paper counts and the latest accepted paper. Private or unknown profiles get the generic card from `/api/og/default.png`.

The frontend has `/u/<username>` (the public page, with Share on LinkedIn / copy link) and `/settings` (profile form, privacy switches, add and remove papers). The account menu links to both.

Explore (Phase 3), public and with no sign-in needed:
- `GET /api/explore` is the feed.
  - It lists accepted papers from public profiles that have a username: latest publication year first, then most recently added.
  - Filters: `college`, `branch`, `venue` (a venue id), `year` and `q` (title keywords), plus `page`. A page has 20 papers, and the response has `has_more`.
  - Keywords are cut down to letters and digits before they reach the database.
  - A student who hides their college is shown without it and never matches a college filter.
- `GET /api/leaderboard?year=` ranks the top 20 colleges for the year (default: this year).
  - Only **Verified author** papers count, and colleges are ranked by paper count.
  - A paper several students from the same college list (same DOI) counts once.
  - Ties share a rank, with students as the tie-breaker. Hidden colleges never count.
- `GET /api/venues/<id>` returns the venue page: the venue card, outcome stats and the latest student papers there.

These responses are cached in memory for 1-10 minutes. The cache is cleared whenever a profile, paper or report changes.

The frontend has `/explore` (search, filters kept in the URL so a filtered view can be shared, and the leaderboard; tapping a college filters the feed) and `/venues/<id>`. Venue names in the finder results and the feed link to the venue page. No new tables, env vars or migrations: the leaderboard uses the `papers_verified_accepted` index from `0003_profiles.sql`.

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

Tests: `python -m pytest -q` (backend). The Cloudflare worker has its own tests: `npm run test:worker` from `frontend/`.

**Frontend (terminal 2)**

```bash
cd frontend && npm install && npm run dev   # http://localhost:5173
```

In dev, Vite proxies `/api` to `127.0.0.1:5000`, so you don't need `VITE_API_URL`.

**Sign-in locally**

Without Supabase settings the app runs fine: the "Sign in" button is hidden, and the waitlist goes to `backend/nivaya.db`. To test Google sign-in locally:

1. Put `SUPABASE_URL` and `SUPABASE_SERVICE_KEY` in `backend/.env`.
2. Create `frontend/.env.local` with `VITE_SUPABASE_URL` and `VITE_SUPABASE_ANON_KEY`.
3. Restart both servers.

## Supabase setup (one time)

1. **Create a project** at [supabase.com](https://supabase.com). The Mumbai (`ap-south-1`) region is closest to your users.
2. **Create the tables.** Open **SQL Editor**, paste all of [`supabase/migrations/0001_init.sql`](supabase/migrations/0001_init.sql), and click **Run**. It creates `profiles`, `waitlist`, `outcome_reports` and `papers`, all with RLS on.
   Then run [`0002_report_verification.sql`](supabase/migrations/0002_report_verification.sql) the same way. It adds the `verification` column, and it must run **before** you deploy a backend that writes to that column. Existing reports marked `verified` become `doi_found`, because the old check only confirmed that the DOI exists.
   Then run [`0003_profiles.sql`](supabase/migrations/0003_profiles.sql), again **before** deploying the Phase 2 backend. It adds `papers.verification`, a one-DOI-per-profile unique index and an index for Phase 3.
   Then run [`0005_usage_events.sql`](supabase/migrations/0005_usage_events.sql). It adds `usage_events` (one anonymous row per venue search: time, country from Cloudflare's `CF-IPCountry`, signed in or not, browser family; admins and bots are skipped) and the `admin_usage_stats` function behind `/admin/stats`. Until it's run, searches simply aren't counted.
   Then run [`0004_institutions.sql`](supabase/migrations/0004_institutions.sql). It adds `college_ror_id` and `college_country` to `profiles` and `outcome_reports`, and backfills rows that used the old college list (country `IN`, plus the ROR id where there's an exact match). The backend works without it until then (no country or ROR data), so the order doesn't matter.
3. **Copy the keys** from **Project Settings → API Keys**:
   - The Project URL goes in `SUPABASE_URL` (Render) and `VITE_SUPABASE_URL` (Cloudflare).
   - The publishable (or legacy anon) key goes in `VITE_SUPABASE_ANON_KEY` (Cloudflare).
   - The secret (or legacy service_role) key goes in `SUPABASE_SERVICE_KEY` (**Render only**). Never put it in the frontend or in git.
4. **Turn on Google sign-in.**
   - In Google Cloud Console, go to **APIs & Services → Credentials → Create credentials → OAuth client ID**. Choose **Web application**, and add the authorized redirect URI `https://<project-ref>.supabase.co/auth/v1/callback`.
   - In Supabase, go to **Authentication → Sign In / Providers → Google**. Turn it on and paste the client ID and secret.
   - In the same Providers list, turn off **Email** so Google is the only way to sign in.
5. **Set the redirect URLs.** In **Authentication → URL Configuration**:
   - Site URL: `https://nivaya.xyz`
   - Redirect URLs: `https://nivaya.xyz/**`, `https://www.nivaya.xyz/**`, `http://localhost:5173/**` and your `*.workers.dev` URL.
6. **Token verification needs no extra setup** for new projects. They sign tokens with asymmetric keys, and the backend fetches the public keys automatically. Older projects on the legacy HS256 secret have two options:
   - Set `SUPABASE_JWT_SECRET` (from **Project Settings → JWT Keys**).
   - Leave it empty. The backend then checks each token with Supabase Auth, which is slightly slower.

### Making yourself an admin

Sign in on the site once so your profile exists. Then run this in the Supabase **SQL Editor**:

```sql
update profiles set is_admin = true where email = 'you@example.com';
```

"Moderate reports" then shows up in your account menu and links to `/admin`.

### Migrating old waitlist emails

If you have a `backend/nivaya.db` from before Supabase, copy its emails over. Run these from `backend/` with the Supabase variables in `.env`. The migration is safe to re-run, because duplicates are skipped.

```bash
python scripts/migrate_waitlist.py nivaya.db --dry-run
```
```bash
python scripts/migrate_waitlist.py nivaya.db
```

The old Render `/tmp/nivaya.db` was wiped on every deploy, so download any emails you still need from it before you switch.

## Deploy

### Backend on Render

1. Push this repo to GitHub.
2. In Render, go to **New → Blueprint**, pick the repo, and it will read `render.yaml`.
3. In the service's **Environment** tab, set:
   - `GROQ_API_KEYS`
   - `SUPABASE_URL` and `SUPABASE_SERVICE_KEY`
   - `SUPABASE_JWT_SECRET`, only for legacy HS256 projects
4. Once your Workers URL is known, set `ALLOWED_ORIGINS` to it, comma-separated with any others.
5. Check `https://<service>.onrender.com/api/health`. It should show `"storage": "supabase"`. If it shows `sqlite`, the Supabase variables are missing and the logs will show an error.

On the free plan the service sleeps when idle, so the first request after a sleep can take about 50 s. The UI tells users this. All data is in Supabase, so redeploys no longer lose anything.

### Frontend on Cloudflare Workers

1. In Cloudflare, go to **Workers & Pages → Create → Workers → Connect to Git** (or deploy from `frontend/` with `npx wrangler deploy`) and pick the repo.
2. Use these build settings:
   - Root directory: `frontend`
   - Build command: `npm run build`
   - Deploy command: `npx wrangler deploy`
   - Build variables:
     - Don't set `VITE_API_URL`: the site calls `/api` on its own origin and the worker proxies it.
     - `VITE_SUPABASE_URL`
     - `VITE_SUPABASE_ANON_KEY` (the publishable key)
     - `NODE_VERSION=20`

     `VITE_*` values are baked into the JavaScript at build time, so redeploy after changing them.
3. Under **Settings → Domains & Routes**, add `nivaya.xyz` and `www.nivaya.xyz`.

`wrangler.jsonc` serves `./dist` as static assets with `not_found_handling: "single-page-application"`, so `/app` works on refresh. It also runs a small worker (`frontend/worker/index.js`) first, but only for two kinds of path:
- **`/u/<username>`**: LinkedIn, WhatsApp and X don't run JavaScript. The worker fetches the profile from the backend (2.5 s timeout) and writes its Open Graph tags into `index.html`. If the backend is asleep or the profile is private, the page is served unchanged with the default tags.
- **`/og/*.png`**: proxies the share image from the backend and caches it at Cloudflare's edge for an hour. Previews then keep loading while the Render free instance sleeps.

- **`/api/*`**: proxied to the backend, so the site only ever calls its own origin (no CORS, and it works the same on `nivaya.xyz` and `*.workers.dev`). The worker adds the visitor's IP (`X-Client-IP`) and country (`X-Client-Country`, from Cloudflare) and signs them with `X-Proxy-Secret`. The backend trusts those headers only when the secret matches its own `PROXY_SECRET`, because anyone can call Render directly and send made-up headers. Without a matching secret, every visitor appears to come from Cloudflare's IPs, so rate limits are shared and the country is Unknown.

The worker reads the backend URL from `vars.API_URL` in `wrangler.jsonc`. It isn't a secret. `wrangler deploy` uses the value in the file, so change it there, not in the dashboard.

**Proxy secret.** Generate a long random value (for example `python -c "import secrets; print(secrets.token_urlsafe(32))"`), then set it in both places:
- Render → your service → **Environment** → `PROXY_SECRET`
- Cloudflare → the worker → **Settings → Variables and Secrets** → add a **Secret** named `PROXY_SECRET` (or `npx wrangler secret put PROXY_SECRET` from `frontend/`)

To check how a profile link will look, paste it into LinkedIn's [Post Inspector](https://www.linkedin.com/post-inspector/). That also refreshes LinkedIn's cache.

## Editing the data

- **venues.json**:
  - Set `verified: true` only after you've checked the publisher and indexing yourself.
  - Leave `typical_deadline_months: []` unless you've confirmed it. The UI then shows "Check site".
  - `apc_inr`: `0` means a free route exists, `null` means unknown, and a number is approximate.
  - `url_kind: "search"` means the link lists past editions rather than this year's call for papers.
- **watchlist.json**: add publishers, domains, regex `text_patterns` or `fake_metric_providers`, each with a `source`. A match turns the badge red with that reason.

Badges are risk signals, not legal verdicts. All copy should keep the line "verify on the official site".
