"""
Main FastAPI application.
"""

import asyncio
import sys

# ----------------------------
# Windows: force Proactor event loop
# ----------------------------
# Playwright's async API spawns the browser as a subprocess, which
# requires asyncio's Proactor event loop on Windows (the Selector
# loop does not implement subprocess_exec and raises
# NotImplementedError).
#
# IMPORTANT: setting the policy here is NOT sufficient on its own.
# When the server is started via `uvicorn app.web.main:app` (CLI or
# import string), uvicorn creates its asyncio event loop via
# asyncio.Runner *before* it imports "app.web.main" -- this module
# (and the policy-setting code below) only runs afterward, inside
# the already-running coroutine, so the Selector loop is already in
# place by then and every Playwright crawl fails.
#
# The real fix lives in run.py, which sets this same policy before
# uvicorn/asyncio are even imported. Always start the server with:
#     python run.py
# NOT with the bare `uvicorn app.web.main:app` CLI on Windows.
#
# This copy is kept as a harmless no-op fallback for the rare case
# this module is imported directly, outside of run.py, before any
# event loop exists.

if sys.platform == "win32":

    asyncio.set_event_loop_policy(
        asyncio.WindowsProactorEventLoopPolicy()
    )

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.web.routes import router


app = FastAPI(

    title="AI SEO Agent",

    version="1.0"

)

# ----------------------------
# Static Files
# ----------------------------

app.mount(

    "/static",

    StaticFiles(directory="static"),

    name="static"

)

# ----------------------------
# Report Downloads
# ----------------------------
# The /audit endpoint returns links built directly from the
# filesystem paths the report generators write to (e.g.
# "data/reports/example.com.pdf" -> "/data/reports/example.com.pdf").
# These directories need to be mounted the same way /static is,
# or those links 404 -- there's otherwise no route serving them.

app.mount(

    "/data/reports",

    StaticFiles(directory="data/reports"),

    name="report_files"

)

app.mount(

    "/reports/json",

    StaticFiles(directory="reports/json"),

    name="json_reports"

)

# ----------------------------
# Templates
# ----------------------------

templates = Jinja2Templates(

    directory="templates"

)

# ----------------------------
# Routes
# ----------------------------

app.include_router(router)