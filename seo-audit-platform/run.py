"""
Local development entrypoint.

Use this instead of `uvicorn app.web.main:app --reload` on Windows.

Why: Crawl4AI/Playwright spawns its browser as an asyncio subprocess,
which requires the ProactorEventLoop on Windows. uvicorn's --reload
mode runs the app through a supervisor/worker process split that, on
Windows, ends up creating the event loop before (or in a way that
bypasses) the ProactorEventLoop policy set in app/web/main.py -- so
--reload reliably breaks Playwright with:

    NotImplementedError (from asyncio subprocess_exec)

Running uvicorn programmatically in a single process, with reload
disabled, avoids that split entirely and guarantees the policy set at
the top of app/web/main.py takes effect before anything touches the
event loop.

Usage:
    python run.py
"""

import sys
import asyncio

if sys.platform == "win32":

    asyncio.set_event_loop_policy(
        asyncio.WindowsProactorEventLoopPolicy()
    )

import uvicorn

# Port 8001, not 8000: this service runs alongside the content-pipeline
# dashboard's FastAPI backend (content_agent.dashboard.api), which already
# occupies 8000. The dashboard's SEO_AUDIT_SERVICE_URL setting expects this
# service at http://localhost:8001 by default -- keep both in sync if you
# change this.

if __name__ == "__main__":

    uvicorn.run(

        "app.web.main:app",

        host="127.0.0.1",

        port=8001,

        reload=False,

        log_level="info",

    )
