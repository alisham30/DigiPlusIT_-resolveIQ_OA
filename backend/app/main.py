"""FastAPI application entry point.

Run from backend/:  uvicorn app.main:app --reload --port 8000
"""
from __future__ import annotations

import asyncio

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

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
