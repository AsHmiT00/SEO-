# Combined project: Content Pipeline + SEO Audit Platform

Two previously-separate apps, wired together, now with dashboard login:

```
combined-project/
├── content-pipeline/       # TiquetesDeVuelos content generation pipeline
│                            # (CLI + dashboard: React + FastAPI, login-gated)
└── seo-audit-platform/     # SEO Audit & Competitor Intelligence platform
                             # (crawler + 8 analyzers + FastAPI)
```

The dashboard's **"Run SEO audit"** button calls the content-pipeline's own
backend, which proxies to the SEO audit platform's `POST /audits/batch` and
polls for the result. The two apps run as separate processes on separate
ports; nothing is merged into one codebase.

The dashboard now requires **login** — a handful of named teammates, not
public signup (see §4).

You need **3 terminals running at once**: SEO audit platform, content-pipeline
backend, content-pipeline frontend.

---

## 0. Prerequisites

- Python 3.11+
- Node.js 18+ and npm
- (Optional) `uv`, if you prefer it over `pip` for the content-pipeline side

---

## 1. Set up the SEO audit platform (`seo-audit-platform/`)

```bash
cd seo-audit-platform
python -m venv .venv

source .venv/bin/activate        # macOS/Linux
.venv\Scripts\activate           # Windows

pip install -r requirements.txt
playwright install
python -m spacy download en_core_web_sm
python download_nltk.py
```

No `.env` file needed for this app — thresholds are hardcoded constants
(`app/config/settings.py`), no LLM key required for crawling/analyzing.

**Run it:**
```bash
python run.py
```
Starts on **http://localhost:8001**. Use `python run.py`, not bare
`uvicorn app.web.main:app` (matters on Windows for Playwright). Leave this
terminal running.

---

## 2. Set up the content pipeline backend (`content-pipeline/`)

Open a **new terminal**, from inside `content-pipeline/`:

```bash
python -m venv .venv
.venv\Scripts\activate           # Windows
# source .venv/bin/activate      # macOS/Linux

pip install -e .
```

```bash
cp .env.example .env
```

Edit `.env`. Two things are **required** before the backend will even start:

### 2a. An LLM key
The backend builds the entire 14-stage pipeline at import time, which needs
a working LLM provider even if you only want to browse existing runs.
Set `LLM_PROVIDER` to one of `anthropic | openai | groq | deepseek | gemini`
and fill in the matching `*_API_KEY`. Notes on each, from real use:

- **`groq`** — free, no credit card, good for quick local testing.
- **`deepseek`** — cheap, reliable, has been the day-to-day default here.
- **`gemini`** — works, but its **free tier is only 20 requests/day per
  model** — this pipeline needs 15-30+ calls per run (retries included),
  so free-tier Gemini will exhaust itself almost every run. Enable billing
  on the Google AI Studio project before relying on it. Also: Google
  deprecates model IDs faster than the others here — if you get a 404
  "model no longer available," check
  https://ai.google.dev/gemini-api/docs/changelog and update `GEMINI_MODEL`.
- **`anthropic`** / **`openai`** — standard paid options.

### 2b. A login secret
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```
Paste the output into `.env` as `SECRET_KEY`. This signs the session
cookie — without it, login will 500 on the first attempt.

Also confirm this matches wherever you started the SEO service in step 1
(matches by default):
```
SEO_AUDIT_SERVICE_URL=http://localhost:8001
```

**Create your first login user** (see §4 for details):
```bash
python manage_users.py add yourname --role admin
```

**Run the backend:**
```bash
uvicorn content_agent.dashboard.api:app --reload --port 8000
```
Leave this terminal running too.

---

## 3. Set up and run the frontend (`content-pipeline/dashboard-frontend/`)

Open a **third terminal**:
```bash
cd content-pipeline/dashboard-frontend
npm install
npm run dev
```
Open **http://localhost:5173** — you'll land on a login screen first.

---

## 4. Login / user management

Login is required for every dashboard route except the login screen itself.
There's no signup form on purpose — for a handful of named teammates,
adding people via a CLI you control is safer than a public registration
endpoint.

**Manage users**, from inside `content-pipeline/` (same folder as `runs/`):
```bash
python manage_users.py add maria --role member   # add / reset password
python manage_users.py add ashmit --role admin
python manage_users.py list
python manage_users.py remove maria
```
This writes to `auth_users.json` in that same folder — bcrypt password
hashes only, never plaintext. That file is already in `.gitignore`; never
commit it.

**How sessions work:** logging in sets a signed, httpOnly JWT cookie
(`session`) — never readable by JavaScript, so an XSS bug in the frontend
can't steal it the way a localStorage token could. Sessions last
`SESSION_MAX_AGE_MINUTES` (default 8 hours), then you log in again. Five
failed login attempts from the same IP+username lock that combination out
for 5 minutes (resets on server restart — fine at this scale).

**Once you have a real staging URL**, add it to `allow_origins` near the
top of `content-pipeline/src/content_agent/dashboard/api.py` — the cookie
won't be sent cross-origin without the exact origin listed there (can't
use `"*"` with credentialed CORS). **This has not been done yet** — it's
still just the two localhost entries.

---

## 5. Using the dashboard

- **"+ New run"** — starts the content pipeline. New fields since the
  original build:
  - **Content format**: `unstructured` (long-form article, default) or
    `structured` (table-heavy route-landing-page layout — 10 fixed
    sections, mandatory Markdown tables for airlines/schedule/pricing).
  - **Origin/Destination IATA** (optional, 3-letter codes) — when filled,
    the pipeline fetches real nonstop-flight data (see §6) instead of
    letting the LLM guess airlines/schedules.
- **"Run SEO audit"** — opens a form: your site (optional, marked
  "primary"), competitor URLs, batch label. Submitting starts a batch on
  the SEO audit platform and polls for results (real crawling + NLP —
  takes a minute or two). Produces a score/grade + report links per site.

---

## 6. Flight-schedule data (Aviationstack)

`AVIATIONSTACK_API_KEY` in `.env` enables real nonstop-flight facts
(airlines, flight numbers, scheduled durations) instead of LLM-guessed
ones. Free tier: 100 requests/month, cached 30 days per route
(`flight_cache/`) to stay within quota. Leave unset to run in degraded
mode — nothing breaks, claims just stay hedged as before.

**Known, fixed data-quality issues** (see `flight_data/aviationstack_adapter.py`):
- Codeshare listings (the same physical flight sold under multiple
  airline codes) are filtered out — only the actual operating carrier
  counts, so a route doesn't get inflated (e.g. 4 real operators showing
  as 10).
- Records older than 14 days are dropped, so airlines that no longer
  actually fly a route don't show up from stale schedule data.
- **Caveat found in practice**: a genuine "fifth-freedom" operator (an
  airline that really does fly the route nonstop with its own aircraft,
  e.g. Emirates on some long-haul-with-a-stop routings) can still be
  missing if Aviationstack's own data mislabels or omits that record —
  this is a data-completeness gap on their end, not something the filter
  logic can fix. If a known real airline is missing from generated
  content, check the raw API response for that route before assuming a
  code bug.

Nothing here ever sources **price** — by design, Aviationstack has no
pricing endpoint, chosen specifically so this integration structurally
cannot cause a wrong-price claim. Pricing stays hedged/placeholder exactly
as before.

---

## 7. What changed since the original two-app integration

**Auth (new, this round):**
- `src/content_agent/auth.py` — bcrypt password hashing, JWT session
  cookies, in-memory login rate limiting.
- `manage_users.py` (repo root) — CLI to add/remove/list users.
- `dashboard/api.py` — `/api/auth/login`, `/logout`, `/me`; every other
  route moved onto a `protected` APIRouter with a router-level auth
  dependency, so a new route is locked by default unless someone
  deliberately opts it out.
- `config.py` — `secret_key`, `session_max_age_minutes`,
  `session_cookie_secure`.
- Frontend: `LoginPage.jsx`, session check on load in `App.jsx`, logout
  button, `credentials: "include"` on every fetch in `api.js`.
- **Fixed while wiring this up**: `bcrypt`/`pyjwt` were imported by
  `auth.py` but missing from `pyproject.toml` — same class of gap as the
  original missing `fastapi`/`uvicorn`. Also: `.env.example` didn't exist
  at all until now; created it with every real setting. Also:
  `.gitignore` was excluding `.env.example` itself (should be committed —
  it has no secrets), fixed to only ignore real `.env`.

**Structured content format + flight data (this round):**
- `content_format` toggle (`unstructured`/`structured`) on `ContentBrief`,
  enforced in outline/writer prompts as a fixed 10-section, table-heavy
  layout for route-landing pages.
- `docx_export.py` gained real Markdown-table rendering — previously any
  `| a | b |` row collapsed into one garbled paragraph.
- `flight_data/` package (Aviationstack adapter, cache, factory,
  prompt-context formatting) + `FlightScheduleStage`, inserted right after
  `ResearchStage` — pipeline is now **14 stages**, not 12 (see §8).
- Two data-quality bugs found and fixed after reviewing real generated
  output: non-URL placeholder links (`[text](CTA)`) slipping past link
  verification, and a table gaining an unspec'd 4th column — see §6 for
  the flight-count/stale-airline fixes.

**LLM provider (this round):**
- `gemini_provider.py` added — Gemini via Google's OpenAI-compatible
  endpoint (reuses the same `openai` client as DeepSeek/Groq, no separate
  SDK). See §2a for its free-tier limitation.
- `llm/base.py` gained a JSON-repair step: some providers (Gemini
  observed doing this) emit invalid JSON escapes (e.g. `\'`, not valid in
  JSON). Now repaired locally before falling back to a full retry
  round-trip to the LLM.

**Reliability fixes (this round, in `orchestrator.py`/`dashboard/api.py`):**
- `Pipeline.reconcile()` self-heals one specific stuck state: every stage
  actually succeeded but the final `COMPLETED` write never landed
  (process died in that narrow window). `load_reconciled()` is now the
  read path everywhere instead of raw `checkpoints.load()`.
- `_run_locked` in `dashboard/api.py` now catches anything escaping a
  background run and persists a proper `FAILED` status with a real error,
  instead of vanishing silently.
- **Known gap, not yet fixed**: a run killed *mid-stage* by a full server
  restart (not just after the last stage) is not caught by either fix
  above — the background thread just dies, no exception is ever raised
  inside the app for `reconcile()`/`_run_locked` to catch. It'll sit at
  "Running" forever until manually deleted from `runs/`. A real fix would
  need an on-startup pass that marks any run stuck in
  `RUNNING`/`AWAITING_APPROVAL` with no recent update as failed. Flagged
  in HANDOFF.md §5 as the suggested next task.

**Original integration (carried over, unchanged this round):**
- `pyproject.toml` — `fastapi`, `uvicorn[standard]`, `python-docx` added
  (were imported but missing).
- `dashboard/api.py` — `POST /api/site-audits` / `GET /api/site-audits/{id}`
  fire-and-poll proxy to the SEO platform.
- Full "Lumina" light-theme redesign of the frontend (sidebar + top-bar,
  Inter type, indigo/teal palette) — see HANDOFF.md §7 for what was
  deliberately left out (no Tailwind CDN, no hotlinked stock images, no
  fabricated dashboard numbers).
- `seo-audit-platform/run.py` — default port 8000 → 8001 (was colliding).

---

## 8. Current pipeline stage order (14 stages)

```
0:  research
1:  flight_schedule
2:  competitor_analysis
3:  strategy_outline
4:  outline_approval        (human gate)
5:  writer
6:  fact_check
7:  optimization
8:  eeat
9:  image_prompts
10: internal_linking_schema
11: humanizer
12: qa
13: publish_approval        (human gate)
```
Sanity-check after any dependency change:
```bash
python -c "import sys; sys.path.insert(0,'src'); from content_agent.pipeline_factory import build_pipeline; p = build_pipeline(); print(len(p.stages), 'stages OK')"
```
Should print `14 stages OK`.

---

## Known limitations (see HANDOFF.md for the full, prioritized list)

- Server-restart-mid-stage can still orphan a run at "Running" — see §7.
- No automated tests yet for `auth.py` or `flight_data/` (everything else
  has pytest coverage; these were verified manually/via smoke test during
  development, not added to the suite).
- Site-audit job progress (separate feature) is still in-memory only —
  restart loses the polling token, though the SEO platform's own SQLite
  keeps the permanent record.
- `content-pipeline/_dashboard_extract/` is a stale duplicate of an older
  `dashboard-frontend/` (pre-auth, pre-flight-data) — left untouched,
  unused, safe to delete whenever convenient.
- CORS `allow_origins` still only lists localhost — must be updated with
  the real staging URL before teammates can log in from it (see §4).