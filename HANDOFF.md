# Project Handoff: ContentOps — Content Pipeline + SEO Audit Platform (Combined)

Paste this whole document as the first message in a new chat to restore full
context. Everything described here is real, already-implemented, and
verified against the actual codebase — not a plan. This supersedes all
earlier handoff documents; where something below contradicts an older
handoff, this one is current.

Repo layout (Windows, as actually run):
`C:\Users\Ashmit\Downloads\seo analyzer+content combined\content-pipeline`,
run via `uvicorn content_agent.dashboard.api:app --reload --port 8000`
**from inside `content-pipeline\`**, not its parent folder.

---

## 1. What this project is

Two FastAPI apps, connected by a thin proxy, sharing one login-gated React
dashboard:

1. **Content pipeline** (`content-pipeline/`) — a **14-stage** AI content
   generation pipeline for TiquetesDeVuelos.com (a multilingual Spanish
   travel site). Takes a topic brief → produces a researched, written,
   fact-checked, optimized, humanized, QA-passed article with SEO metadata,
   image prompts, and JSON-LD schema. Two human approval gates (outline,
   final publish). Fully checkpointed/resumable. Has a CLI and a React +
   FastAPI dashboard, now behind login.

2. **SEO audit platform** (`seo-audit-platform/`) — crawls a URL (or a
   batch: your site + competitors), runs 8 deterministic SEO analyzers,
   produces a weighted score + HTML/PDF/JSON reports, stores everything in
   SQLite. No LLM in this path — pure crawl + analyze + score.

3. **The connection**: the dashboard's "Run SEO audit" button calls the
   content-pipeline's own backend, which proxies to the SEO platform's
   `POST /audits/batch` and polls for the result. Separate processes,
   separate ports (8000 and 8001); nothing merged into one codebase.

4. **The login layer** (new): every dashboard route requires a session.
   Bcrypt-hashed passwords, httpOnly signed JWT session cookie, in-memory
   rate limiting, a CLI (`manage_users.py`) to add/remove named teammates —
   deliberately no public signup form.

---

## 2. Full file structure (current, verified against the actual repo)

```
combined-project/
├── README.md                          # setup/run instructions (updated)
├── HANDOFF.md                         # this file
│
├── content-pipeline/
│   ├── pyproject.toml                 # deps incl. fastapi/uvicorn/python-docx/bcrypt/pyjwt
│   ├── .env.example                   # NEW -- didn't exist before this round; every real setting
│   ├── manage_users.py                # NEW -- CLI: add/remove/list dashboard login users
│   ├── auth_users.json                # created by manage_users.py; gitignored, bcrypt hashes only
│   ├── runs/                          # RunState JSON checkpoints
│   ├── flight_cache/                  # one JSON file per route, 30-day TTL (Aviationstack)
│   ├── src/content_agent/
│   │   ├── auth.py                    # NEW -- bcrypt hashing, JWT session cookies, rate limiting
│   │   ├── config.py                  # Settings; has llm_provider incl. "gemini", secret_key, etc.
│   │   ├── models.py                  # ContentBrief (+content_format, origin/destination_iata),
│   │   │                               #   RunState (+flight_route_facts), FlightRouteFacts,
│   │   │                               #   DirectFlightObservation, all Pydantic contracts
│   │   ├── orchestrator.py            # Pipeline: start/resume/approve/reject + reconcile() self-heal
│   │   ├── pipeline_factory.py        # build_pipeline() -- 14 stages, see §8 in README
│   │   ├── checkpoint.py              # CheckpointStore, one JSON file per run_id, atomic writes
│   │   ├── cli.py                     # Typer CLI entrypoint
│   │   ├── entry_requirements.py      # visa/entry-requirement ground truth (Mexico only, see §5)
│   │   ├── site_discovery.py          # sitemap fetch for InternalLinkingSchemaStage
│   │   ├── utils.py
│   │   ├── stages/                    # 14 pipeline stages (research -> publish_approval)
│   │   │   └── flight_schedule_stage.py  # cache-first, never raises, degrades gracefully
│   │   ├── llm/                       # LLMProvider ABC + 5 impls
│   │   │   ├── base.py                # generate_structured() + JSON-escape repair (see §4)
│   │   │   ├── anthropic_provider.py, openai_provider.py, groq_provider.py,
│   │   │   │   deepseek_provider.py, gemini_provider.py  # gemini is NEW this round
│   │   │   └── factory.py             # branches on settings.llm_provider, incl. "gemini"
│   │   ├── flight_data/               # NEW package this round
│   │   │   ├── base.py                # FlightScheduleAdapter ABC + NoOpFlightScheduleAdapter
│   │   │   ├── aviationstack_adapter.py  # real adapter; codeshare + staleness filters (see §6)
│   │   │   ├── cache.py                # FlightDataCache, atomic write, TTL
│   │   │   ├── factory.py              # get_flight_schedule_adapter()
│   │   │   └── prompt_context.py       # single source of truth for how flight facts get worded
│   │   ├── research/                  # SearchAdapter ABC + Serper/NoOp impls
│   │   └── dashboard/
│   │       ├── api.py                 # FastAPI app: auth endpoints (public) +
│   │       │                          #   protected router (everything else, incl. run CRUD,
│   │       │                          #   approve/reject/resume, docx export, site-audit proxy)
│   │       └── docx_export.py         # markdown -> .docx; NOW renders real Markdown tables
│   ├── tests/                         # pytest suite -- NOTE: no auth.py or flight_data/ tests yet
│   ├── _dashboard_extract/            # STALE duplicate of an old dashboard-frontend/ (pre-auth,
│   │                                  #   pre-flight-data) -- unused, safe to delete
│   └── dashboard-frontend/            # React + Vite dashboard (Lumina theme, now login-gated)
│       ├── index.html
│       ├── vite.config.js             # proxies /api -> localhost:8000
│       └── src/
│           ├── main.jsx
│           ├── App.jsx                # session check on load, gates entire app behind LoginPage,
│           │                          #   logout button in sidenav
│           ├── api.js                 # credentials:"include" on every fetch; login/logout/getMe
│           ├── index.css              # Lumina design tokens + login/logout style additions
│           └── components/
│               ├── LoginPage.jsx      # NEW -- the login form
│               ├── Icon.jsx, StatusTag.jsx, Dashboard.jsx, RunBoard.jsx, RunDetail.jsx,
│               │   NewRunModal.jsx (now has content_format + IATA fields),
│               │   SiteAuditModal.jsx, SiteAuditResults.jsx
│
└── seo-audit-platform/                # unchanged this round -- see its own §5/§6 history
    ├── run.py                         # port 8001 (was 8000, collided)
    ├── requirements.txt
    ├── app/
    │   ├── ai/                        # still empty stubs except context_builder.py
    │   ├── analyzers/                 # 8 production analyzers + core/
    │   ├── crawler/, nlp/, reports/, storage/, web/
    └── tests/
```

---

## 3. The integration contract (content-pipeline <-> SEO platform)

Unchanged from the original integration -- see README.md §5 for the current
usage description. Full contract detail (request/response shapes,
fire-and-poll pattern, why polling instead of blocking) is in git history
of this file if needed; the shapes haven't changed this round.

---

## 4. What's fully built and verified this round (do not redo)

**Auth:**
- [x] `auth.py`: bcrypt hash/verify, JWT create/decode with expiry, 5-attempt
      rate limiting per (IP, username) with 5-minute lockout, timing-attack
      hygiene on unknown usernames (dummy bcrypt check either way).
- [x] `manage_users.py`: add/remove/list, min-8-char password, confirm-match.
- [x] `dashboard/api.py`: `/api/auth/login|logout|me` are the only public
      routes; every other route lives on a `protected` APIRouter with a
      single router-level `Depends(auth.get_current_user)` -- new routes are
      locked by default.
- [x] Frontend: session check on mount (`getMe()`), `LoginPage.jsx`, logout,
      auth-error detection in `api.js` that drops back to login mid-session.
- [x] **Tested end-to-end with FastAPI's TestClient against the real
      `api.py`** (not a mock): unauthenticated -> 401; wrong password -> 401;
      correct login -> 200 + real signed cookie; cookie unlocks protected
      routes; 6th rapid-fail login -> 429; logout -> 401 again on next call.
      All passed.
- [x] Fixed while building this: `bcrypt`/`pyjwt` missing from
      `pyproject.toml` (imported, not declared -- same bug class as the
      original missing fastapi/uvicorn); `.env.example` didn't exist at all;
      `.gitignore` was excluding `.env.example` itself (backwards -- fixed).

**Structured content format:**
- [x] `content_format` field + validator on `ContentBrief`
      (`unstructured`/`structured`).
- [x] Fixed 10-section outline spec + writer spec for `structured` mode,
      mandatory Markdown tables with column-discipline rules (once a
      table's columns are fixed, don't add/merge/rename -- extra facts go in
      intro/Tips instead).
- [x] `docx_export.py`: real Markdown-table rendering added (`Light Grid
      Accent 1` style, bold header) -- previously every table row collapsed
      into one garbled paragraph. Verified via unit test (3x3 table) and a
      real exported docx (4 real tables rendered correctly end-to-end).
- [x] Two bugs found + fixed after reviewing that real docx: non-URL
      placeholder links (`[text](CTA)`) slipping past link verification
      (fixed via shape-based `_URL_SHAPE_RE`, not a hardcoded denylist);
      an airlines table gaining an unspec'd 4th column (fixed via explicit
      column-discipline rule, applied to all 3 table-bearing sections).

**Flight-schedule data:**
- [x] `flight_data/` package: adapter ABC + NoOp fallback, real Aviationstack
      adapter (via `/v1/flights`, not the paid-only `/v1/routes`), file
      cache (30-day TTL, atomic write), factory, prompt-context formatter
      used identically by outline/writer/fact-check so none of them drift
      into different claims about what's verified.
- [x] `FlightScheduleStage` -- cache-first, constructs its own
      adapter/cache from `deps.settings` (no `Dependencies` changes needed),
      never raises, always degrades gracefully.
- [x] `ContentBrief.origin_iata`/`.destination_iata` -- validated, explicit
      fields (not parsed from free-text topic, to avoid silently querying
      the wrong route).
- [x] Verified: IATA validator normalizes/rejects correctly; cache
      fresh-hit/stale-expire; full stage run against a mocked realistic
      payload (2 airlines, correct duration math); a second run of the same
      route made zero additional API calls (mock call-count assertion) --
      confirms the caching actually works, not just exists.
- [x] **Two real data-quality bugs found after a live user reported wrong
      output, fixed and tested**:
  1. **Codeshare inflation** (10 airlines reported, should've been 4) --
     fixed by skipping any record where `flight.codeshared` is present,
     keeping only the actual operating carrier. Tested against a mock
     7-record payload (2 codeshares + 5 real) -> correctly reduced to the
     real count.
  2. **Stale/defunct airline showing up** (an airline closed since 2021
     still appeared) -- fixed via a 14-day recency filter on `flight_date`.
     Same mock test covers this (one stale record correctly dropped).
  - **Caveat, not fully resolved**: after applying both fixes, the user
    reported a *new* problem -- a real, currently-operating airline
    (Emirates, confirmed via search to genuinely fly the route nonstop)
    got dropped too. Root cause undetermined without seeing the raw API
    response -- either Aviationstack itself mislabels/omits that airline's
    record, or there's a subtlety in how fifth-freedom flights are
    represented that the current filter doesn't handle. **Next session:
    get a real raw payload for a route with a known fifth-freedom
    carrier and diagnose before changing the filter further** -- don't
    guess at field names again.

**LLM provider (Gemini added):**
- [x] `gemini_provider.py` -- via Google's OpenAI-compatible endpoint, same
      `openai` client pattern as DeepSeek/Groq, no new SDK dependency.
- [x] `config.py`/`factory.py` updated for the 5th provider; switching
      providers is a one-line `.env` change (`LLM_PROVIDER=...`), no code
      change, by design of the existing factory pattern.
- [x] Default model updated **twice** in real use: `gemini-2.5-flash` ->
      hit a live 404 ("no longer available to new users") -> corrected to
      `gemini-3.5-flash` (current GA/stable as of mid-2026, confirmed via
      search). **If this happens again, check
      https://ai.google.dev/gemini-api/docs/changelog** -- Google's model
      lineup moves faster than the other providers here.
- [x] **Known, real limitation, not a code bug**: Gemini's free tier is
      20 requests/day per model. This pipeline needs 15-30+ LLM calls per
      run. Confirmed via two separate live 429 errors on real runs (stages
      9 and 10 respectively, on different attempts). Billing must be
      enabled on the Google AI Studio project for Gemini to be viable here
      -- flagged clearly in README, not something to try to route around.
- [x] `llm/base.py` -- added `_repair_invalid_escapes()`: some providers
      (Gemini, observed live) emit JSON with invalid escapes (e.g. `\'`,
      not valid JSON) that fail `model_validate_json` outright. Now
      repaired locally (regex-doubles the stray backslash) before falling
      back to a full LLM retry round-trip. **Tested against the exact
      error shape from a real failure** (`Invalid \escape` on an EEAT-stage
      response containing `testimonios falsos`) -- confirmed fix works,
      confirmed valid escapes (`\n`, `\"`) are left untouched.

**Reliability (orchestrator/api):**
- [x] `Pipeline.reconcile()` -- self-heals the specific case where every
      stage succeeded but the trailing `COMPLETED` write never landed
      (process died in that exact window). `load_reconciled()` is now used
      everywhere instead of raw `checkpoints.load()`. Narrow by design:
      does not touch a genuinely-running or genuinely-failed run.
- [x] `_run_locked` (`dashboard/api.py`) -- catches anything escaping a
      background run, persists `FAILED` with a real traceback-derived
      message, instead of the run vanishing silently at "Running" forever.
      **User confirmed this fix worked** on real previously-stuck runs.
- [ ] **NOT fixed, flagged as next priority** -- see §5.

---

## 5. What's explicitly NOT built / next priorities

**Highest priority -- mid-stage server-restart orphaning (new gap, found live):**
A run was observed stuck at "Running" (stage 8 of 14) after the dev server
disconnected and reconnected mid-run. Root cause: the background thread
executing that stage was killed outright by the server restart -- no
exception was ever raised *inside* the running Python process for either
`reconcile()` or `_run_locked`'s try/except to catch, because the whole
process died, not just the task. Both existing fixes only handle failures
that happen *while the process is still alive*. This is a different failure
mode from the one `reconcile()`/`_run_locked` were built for (which was:
process alive, but the final status write silently failed or a background
exception vanished).

**Concrete next step**: on app startup, scan all runs for
`status in (RUNNING, AWAITING_APPROVAL)` whose `updated_at` is older than
some threshold (a few minutes) with no plausible in-process owner, and mark
them `FAILED` with an "orphaned by server restart" message -- mirroring the
spirit of `reconcile()` but for this different, provably-safe case. Needs
`orchestrator.py` startup wiring, not just the read-path fix that exists
today. **This was proposed in conversation but never actually implemented
in code -- do not assume it exists.**

**Also outstanding, from the flight-data work:**
- Emirates-missing caveat from §4 -- needs a real raw Aviationstack payload
  to diagnose properly, not more guessing.

**Also outstanding, general:**
1. No pytest coverage for `auth.py` or `flight_data/` -- both were verified
   via manual smoke tests / TestClient runs during development, not added
   as permanent regression tests. Given how much real back-and-forth
   debugging both areas needed already, this is worth doing before either
   changes again.
2. CORS `allow_origins` in `dashboard/api.py` still only has the two
   localhost entries -- must add the real staging URL once it exists, or
   the session cookie won't be sent cross-origin and login will silently
   appear broken from that URL specifically.
3. `entry_requirements.py` still only covers Mexico -- unrelated to this
   round's work, still pending if new destination countries come into use.
4. Site-audit job store (separate feature, SEO-platform proxy) is still
   in-memory only, loses the polling token on restart. Long-standing, low
   priority -- the SEO platform's own SQLite keeps the real record either way.
5. `content-pipeline/_dashboard_extract/` -- stale pre-auth, pre-flight-data
   duplicate of the frontend. Never wired into anything, safe to delete.
6. SEO audit platform's own roadmap (`app/ai/*` stubs, `eeat_analyzer.py`/
   `ux_analyzer.py` not wired into `seo_engine.py`, sitemap discovery not
   wired into batch flow, `app/config/settings.py` vs
   `analyzers/core/constants.py` drift) -- untouched this round, still true
   from its original handoff.

---

## 6. Known pre-existing bugs (already fixed, for the record)

Carried forward from earlier sessions, still valid:
- `SQLiteStorage.load_audit()`/`.update_audit()` called nonexistent
  Repository methods -- fixed (returns None with warning / raises
  NotImplementedError clearly). Neither called from any route today.
- `pyproject.toml`/`requirements.txt` missing `fastapi`/`uvicorn` -- fixed
  in both original files.
- `run.py` (SEO platform) port collision -- fixed to 8001.
- `RunDetail.jsx` orphaned CSS variables, `NewRunModal.jsx` unstyled
  `.field-row` -- both fixed.

This round's fixes, all described in full in §4 above:
- `pyproject.toml` missing `bcrypt`/`pyjwt`.
- Missing `.env.example`; `.gitignore` backwards-excluding it.
- `docx_export.py` had zero Markdown-table support.
- `internal_linking_schema_stage.py`'s link-verification regex missed
  non-URL placeholder links.
- Writer stage let a table gain an unspecified extra column.
- Aviationstack adapter counted codeshares as distinct airlines and
  trusted stale schedule records with no recency filter.
- `llm/base.py` had no tolerance for provider-emitted invalid JSON escapes.
- `orchestrator.py`/`dashboard/api.py` -- stuck-at-"Running"-forever bug
  (the *end-of-pipeline* case; the mid-stage/server-restart case is
  **still open**, see §5).
- `dashboard/api.py` -- raw `pydantic.ValidationError` on a bad
  `ContentBrief` construction inside `create_run()` fell through to a bare
  500; now converted to a clean 422 with field-level detail.

---

## 7. Deliberate scope decisions (read before "fixing" these)

Carried over from the original UI redesign, still true:
- No Tailwind CDN -- real CSS custom properties in `index.css` instead.
- No hotlinked stock photos from the original mockups.
- No fabricated dashboard numbers/fake activity feed -- real data or an
  honest "not built yet" empty state.

New this round:
- **No public signup form for the dashboard.** Adding teammates is a
  deliberate CLI action (`manage_users.py`) by whoever controls the
  server, not self-service -- appropriate for a handful of named
  teammates, not appropriate to "fix" into a signup flow without a real
  reason.
- **Sessions are plain expiring JWTs, no refresh-token machinery.** At
  this scale (a few teammates), the added complexity of refresh tokens
  isn't worth it -- a person just logs in again after 8 hours.
- **Login rate limiting is in-memory, resets on restart.** A persistent
  store (Redis, DB table) would be overkill for a handful of users on an
  internal tool; don't add one without a real reason to.
- **Aviationstack's `/v1/routes` endpoint is deliberately not used** --
  it's paid-Basic-plan-only and 403s on a free key. The adapter uses
  `/v1/flights?dep_iata=..&arr_iata=..` instead, which only returns
  nonstop legs by construction -- this is treated as a feature (clean scope
  boundary: confirmed nonstop only, never connections, never price), not
  a limitation to work around.

---

## 8. How to run (full detail in README.md, summary here)

3 processes:
```bash
# 1. SEO audit platform (port 8001)
cd seo-audit-platform && python run.py

# 2. Content-pipeline backend (port 8000) -- needs an LLM key + SECRET_KEY in .env first
cd content-pipeline && uvicorn content_agent.dashboard.api:app --reload --port 8000

# 3. Frontend (port 5173)
cd content-pipeline/dashboard-frontend && npm run dev
```
Open `http://localhost:5173` -- login screen first. Create a user with
`python manage_users.py add yourname --role admin` from inside
`content-pipeline/` before your first login attempt.

**Sanity-check the pipeline stage count after any dependency change:**
```bash
python -c "import sys; sys.path.insert(0,'src'); from content_agent.pipeline_factory import build_pipeline; p = build_pipeline(); print(len(p.stages), 'stages OK')"
```
Should print `14 stages OK`.

**Common pitfalls already hit, worth knowing:**
- Backend won't start without both a valid LLM key *and* `SECRET_KEY` set
  -- auth is now wired at import time via the `protected` router, and the
  LLM provider is still built at import time as before.
- A run stuck at "Running" with a fully-advanced progress bar and no
  visible error may be the still-open mid-stage/server-restart case (§5) --
  check whether the server actually restarted while it was running before
  assuming `reconcile()` should have caught it (it only catches the
  end-of-pipeline case).
- Gemini quota errors (`429 RESOURCE_EXHAUSTED`) are a real daily-quota
  wall on the free tier, not a bug -- see §4.

---

## 9. Suggested next task (if the person doesn't specify one)

**§5's mid-stage server-restart orphaning fix** is the highest-priority
open item -- it's a real, live-observed gap (not hypothetical), and the
existing `reconcile()`/`_run_locked` fixes give a clear pattern to extend:
add an on-startup scan in `orchestrator.py` (or wherever `build_pipeline()`
is called from `dashboard/api.py`) that marks any run stuck in
`RUNNING`/`AWAITING_APPROVAL` with a stale `updated_at` as `FAILED`, the
same self-healing philosophy as `reconcile()` but for a process-died case
instead of a last-write-lost case.

Second priority: get a real raw Aviationstack payload for a route with a
known fifth-freedom carrier (the Emirates/BOG-MIA case) and diagnose the
missing-airline issue properly before touching the filter logic again.