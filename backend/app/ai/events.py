"""Agent event bus: persists every agent decision and streams it live via SSE."""
from __future__ import annotations

import asyncio
import json

from sqlalchemy.orm import Session

from ..models import AgentEvent

# ticket_id -> set of subscriber queues
_subscribers: dict[int, set[asyncio.Queue]] = {}
_loop: asyncio.AbstractEventLoop | None = None


def set_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _loop
    _loop = loop


def subscribe(ticket_id: int) -> asyncio.Queue:
    q: asyncio.Queue = asyncio.Queue()
    _subscribers.setdefault(ticket_id, set()).add(q)
    return q


def unsubscribe(ticket_id: int, q: asyncio.Queue) -> None:
    _subscribers.get(ticket_id, set()).discard(q)


def emit(db: Session, ticket_id: int, kind: str, payload: dict) -> None:
    """Persist an event and push it to live SSE subscribers.

    Called from worker threads, so cross-thread delivery goes through the app
    event loop.
    """
    event = AgentEvent(ticket_id=ticket_id, kind=kind, payload_json=json.dumps(payload))
    db.add(event)
    db.commit()

    message = {"kind": kind, "payload": payload, "created_at": event.created_at.isoformat()}
    if _loop is not None:
        for q in list(_subscribers.get(ticket_id, set())):
            _loop.call_soon_threadsafe(q.put_nowait, message)
