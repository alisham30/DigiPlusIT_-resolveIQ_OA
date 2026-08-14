"""Ticket CRUD, lifecycle, SSE activity stream, and the learning loop."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..ai import events
from ..ai.client import AIUnavailable
from ..ai.distiller import distill_resolution
from ..ai.investigator import run_analysis
from ..db import SessionLocal, get_db
from ..models import AgentEvent, Comment, Ticket, utcnow
from ..schemas import (
    STATUS_TRANSITIONS,
    AgentEventOut,
    CommentCreate,
    CommentOut,
    ResolveRequest,
    TicketCreate,
    TicketListItem,
    TicketOut,
    TicketUpdate,
)

router = APIRouter(prefix="/tickets", tags=["tickets"])


@router.post("", response_model=TicketOut, status_code=201)
def create_ticket(payload: TicketCreate, background: BackgroundTasks, db: Session = Depends(get_db)):
    ticket = Ticket(**payload.model_dump())
    db.add(ticket)
    db.commit()
    background.add_task(run_analysis, ticket.id)
    return ticket


@router.get("", response_model=list[TicketListItem])
def list_tickets(
    db: Session = Depends(get_db),
    status: str | None = Query(default=None),
    category: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
    source: str | None = Query(default=None),
    limit: int = Query(default=100, le=500),
):
    query = db.query(Ticket)
    if status:
        query = query.filter(Ticket.status == status)
    if category:
        query = query.filter(Ticket.category == category)
    if priority:
        query = query.filter(Ticket.priority == priority)
    if source:
        query = query.filter(Ticket.source == source)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Ticket.summary.ilike(like), Ticket.description.ilike(like)))
    return query.order_by(Ticket.created_at.desc()).limit(limit).all()


def _get_ticket(db: Session, ticket_id: int) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(404, f"ticket {ticket_id} not found")
    return ticket


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(ticket_id: int, db: Session = Depends(get_db)):
    return _get_ticket(db, ticket_id)


@router.patch("/{ticket_id}", response_model=TicketOut)
def update_ticket(ticket_id: int, payload: TicketUpdate, db: Session = Depends(get_db)):
    ticket = _get_ticket(db, ticket_id)
    data = payload.model_dump(exclude_unset=True)
    new_status = data.pop("status", None)
    if new_status and new_status != ticket.status:
        allowed = STATUS_TRANSITIONS.get(ticket.status, set())
        if new_status not in allowed:
            raise HTTPException(422, f"cannot move {ticket.status} -> {new_status}; allowed: {sorted(allowed)}")
        ticket.status = new_status
    for key, value in data.items():
        setattr(ticket, key, value)
    db.commit()
    return ticket


@router.post("/{ticket_id}/resolve", response_model=TicketOut)
def resolve_ticket(
    ticket_id: int, payload: ResolveRequest, background: BackgroundTasks, db: Session = Depends(get_db)
):
    ticket = _get_ticket(db, ticket_id)
    if ticket.status in ("resolved", "closed"):
        raise HTTPException(422, "ticket is already resolved")
    ticket.status = "resolved"
    ticket.resolution_note = payload.resolution_note
    ticket.resolved_at = utcnow()
    db.commit()
    background.add_task(_learn_from_resolution, ticket.id)
    return ticket


def _learn_from_resolution(ticket_id: int) -> None:
    """The learning loop: resolved ticket -> new KB article."""
    db = SessionLocal()
    try:
        ticket = db.get(Ticket, ticket_id)
        if ticket is None or not ticket.resolution_note:
            return
        article = distill_resolution(db, ticket)
        if article:
            events.emit(db, ticket_id, "status",
                        {"text": f'Learned: new KB article #{article.id} "{article.title}"', "final": True})
    except Exception:
        pass
    finally:
        db.close()


@router.post("/{ticket_id}/reanalyze", status_code=202)
def reanalyze(ticket_id: int, background: BackgroundTasks, db: Session = Depends(get_db)):
    ticket = _get_ticket(db, ticket_id)
    db.query(AgentEvent).filter(AgentEvent.ticket_id == ticket.id).delete()
    ticket.analysis_status = "pending"
    db.commit()
    background.add_task(run_analysis, ticket.id)
    return {"status": "queued"}


@router.get("/{ticket_id}/comments", response_model=list[CommentOut])
def list_comments(ticket_id: int, db: Session = Depends(get_db)):
    _get_ticket(db, ticket_id)
    return db.query(Comment).filter(Comment.ticket_id == ticket_id).order_by(Comment.created_at).all()


@router.post("/{ticket_id}/comments", response_model=CommentOut, status_code=201)
def add_comment(ticket_id: int, payload: CommentCreate, db: Session = Depends(get_db)):
    _get_ticket(db, ticket_id)
    comment = Comment(ticket_id=ticket_id, **payload.model_dump())
    db.add(comment)
    db.commit()
    return comment


@router.get("/{ticket_id}/similar")
def similar_tickets(ticket_id: int, db: Session = Depends(get_db)):
    """Deterministic pre-check results for the side panel (no LLM involved)."""
    ticket = _get_ticket(db, ticket_id)
    if not ticket.embedding:
        return {"available": False, "reason": "ticket not embedded (AI unavailable at creation)", "matches": []}
    from .. import config
    from ..ai import vectors

    hits = vectors.search_tickets(db, ticket.embedding, k=3, statuses=("resolved", "closed"), exclude_id=ticket.id)
    hits = [(t, s) for t, s in hits if s >= config.SIMILARITY_FLOOR]
    return {
        "available": True,
        "matches": [
            {"ticket_id": t.id, "summary": t.summary, "category": t.category,
             "priority": t.priority, "similarity": round(score, 3)}
            for t, score in hits
        ],
    }


@router.get("/{ticket_id}/events", response_model=list[AgentEventOut])
def list_events(ticket_id: int, db: Session = Depends(get_db)):
    _get_ticket(db, ticket_id)
    return db.query(AgentEvent).filter(AgentEvent.ticket_id == ticket_id).order_by(AgentEvent.id).all()


@router.get("/{ticket_id}/events/stream")
async def stream_events(ticket_id: int):
    """SSE stream of agent activity: replays persisted events, then live ones."""

    async def generator():
        db = SessionLocal()
        try:
            persisted = db.query(AgentEvent).filter(AgentEvent.ticket_id == ticket_id).order_by(AgentEvent.id).all()
            done = False
            for e in persisted:
                message = {"kind": e.kind, "payload": e.payload, "created_at": e.created_at.isoformat()}
                done = done or e.payload.get("final", False)
                yield f"data: {json.dumps(message)}\n\n"
            ticket = db.get(Ticket, ticket_id)
            if done or ticket is None or ticket.analysis_status in ("done", "fallback", "failed", "skipped"):
                yield 'data: {"kind": "eof"}\n\n'
                return
        finally:
            db.close()

        queue = events.subscribe(ticket_id)
        try:
            while True:
                try:
                    message = await asyncio.wait_for(queue.get(), timeout=15)
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
                    continue
                yield f"data: {json.dumps(message)}\n\n"
                if message.get("payload", {}).get("final"):
                    yield 'data: {"kind": "eof"}\n\n'
                    return
        finally:
            events.unsubscribe(ticket_id, queue)

    return StreamingResponse(generator(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
