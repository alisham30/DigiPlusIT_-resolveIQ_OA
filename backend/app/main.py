"""FastAPI application entry point.

Run from backend/:  uvicorn app.main:app --reload --port 8000
"""
from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .ai import events
from .db import init_db
from .routes import analytics, chat, kb, tickets

app = FastAPI(
    title="ResolveIQ - AI-powered service desk",
    description="Submit and manage support tickets; an Investigator agent analyzes each one "
    "against a knowledge base distilled from real ticket history.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup() -> None:
    # Fresh environment (e.g. first boot on a deploy host): restore the
    # pre-seeded snapshot so the app starts with full data instantly.
    db_file = config.BASE_DIR / "servicedesk.db"
    snapshot = config.DATA_DIR / "seed.db"
    if not db_file.exists() and snapshot.exists():
        shutil.copy(snapshot, db_file)
    init_db()
    events.set_loop(asyncio.get_running_loop())


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    return JSONResponse(status_code=500, content={"detail": f"internal error: {type(exc).__name__}"})


@app.get("/api/health")
def health():
    return {"status": "ok", "ai_configured": config.ai_available()}


app.include_router(tickets.router, prefix="/api")
app.include_router(kb.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")

# Single-service deployment: serve the built frontend if it exists.
# In development the Vite dev server (port 5173) is used instead.
_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
if _dist.exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        file = _dist / path
        if path and file.is_file():
            return FileResponse(file)
        return FileResponse(_dist / "index.html")  # SPA fallback (/, /portal)
