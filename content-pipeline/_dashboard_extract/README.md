# Content Ops Dashboard

A web dashboard for `tiquetes-content-agent`: start runs, watch them move
through the pipeline, approve/reject at the two human gates, and download
the finished article as a `.docx`. No CMS involved — publishing is still
manual, the dashboard just replaces the CLI for day-to-day use.

It does **not** replace the CLI or add a new persistence layer. It reads
and writes the exact same `runs/<run_id>.json` checkpoints, so you can mix
CLI and dashboard freely on the same run.

## What's included

```
backend/dashboard/
├── __init__.py
├── api.py            # FastAPI app — wraps your existing Pipeline
└── docx_export.py     # RunState -> .docx (python-docx, no new deps beyond that)

frontend/               # Vite + React, single page
├── package.json
├── vite.config.js
├── index.html
└── src/
    ├── main.jsx
    ├── App.jsx
    ├── api.js
    ├── index.css
    └── components/
        ├── RunBoard.jsx    # left-hand run list
        ├── RunDetail.jsx   # right-hand detail / approve-reject / draft / download
        └── NewRunModal.jsx # "start a new run" form
```

## 1. Install into your repo

Copy the dashboard package into your source tree:

```bash
cp -r backend/dashboard src/content_agent/dashboard
```

Copy the frontend wherever you like at the repo root, e.g.:

```bash
cp -r frontend dashboard-frontend
```

Add two dependencies to `pyproject.toml` (only new ones — everything else
you already have):

```toml
fastapi = "*"
uvicorn = "*"
python-docx = "*"
```

Then `uv sync` (or `pip install fastapi uvicorn python-docx`).

## 2. Run it

Backend (from repo root, same place you run `content-agent`):

```bash
uvicorn content_agent.dashboard.api:app --reload --port 8000
```

Frontend:

```bash
cd dashboard-frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` to `localhost:8000`
(see `vite.config.js`), so no CORS setup is needed beyond what's already
in `api.py`.

## 3. How it works

- **Starting a run** writes the initial `PENDING` checkpoint immediately
  (so it shows up on the board), then hands the actual pipeline run —
  which blocks on LLM calls — to a small thread pool. The frontend polls
  `GET /api/runs/{id}` every 2s, which just re-reads the checkpoint file,
  so progress reflects reality even across backend restarts.
- **Approve / reject** work the same way: reject is synchronous (no LLM
  calls, so no reason to background it); approve resumes the pipeline in
  the thread pool, same as start.
- **A per-`run_id` lock** (`api.py`, `_locks`) stops a second click from
  racing a background thread that's still writing the checkpoint for that
  run. Duplicate clicks are silently ignored rather than erroring — the
  poll loop will catch the frontend up either way.
- **The two approval gates render differently**: at `outline_approval` the
  panel shows the chosen title, meta description, and section headings so
  you can review structure before the draft is written; at
  `publish_approval` it shows the full draft body instead, since that's
  the final humanized/QA-passed article.
- **`.docx` export** (`docx_export.py`) picks the most-processed draft
  available — QA's `revised_draft` if the run reached QA, else
  Humanizer's, else the raw `Draft` — and renders headings, bullet/numbered
  lists, and `**bold**` spans into a real Word document, with a small
  metadata table (keyword, page type, country, language, meta description)
  up top and suggested internal links as an appendix. It only handles the
  markdown shapes your stages actually produce, not arbitrary markdown.

## 4. Notes / things you'll likely want next

- **Auth**: none. Fine for local/single-user use as described in the
  handoff doc; add something (even HTTP basic auth via a reverse proxy)
  before exposing this beyond localhost.
- **Concurrent runs**: the thread pool defaults to 4 workers
  (`ThreadPoolExecutor(max_workers=4, ...)` in `api.py`) — bump it if you
  routinely run more in parallel, but remember each worker is holding an
  LLM call, so scale with your rate limits in mind, not just CPU count.
- **Resume UI** only appears for `FAILED` runs. If you want a manual
  "re-run this stage anyway" button for other states, that's a one-line
  change to the `resume_run` guard in `api.py`.
