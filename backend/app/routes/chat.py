"""Copilot chat endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..ai.client import AIUnavailable
from ..ai.copilot import run_chat
from ..db import get_db
from ..models import Ticket
from ..schemas import ChatRequest

router = APIRouter(prefix="/tickets/{ticket_id}/chat", tags=["copilot"])


@router.post("")
def chat(ticket_id: int, payload: ChatRequest, db: Session = Depends(get_db)):
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(404, f"ticket {ticket_id} not found")
    history = [m.model_dump() for m in payload.messages]
    try:
        return run_chat(db, ticket, history)
    except AIUnavailable:
        raise HTTPException(503, "AI is not configured (set OPENAI_API_KEY in backend/.env)")
    except Exception as e:
        raise HTTPException(502, f"copilot error: {type(e).__name__}")
