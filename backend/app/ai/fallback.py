"""Fallback triage: one structured call, no tools, no autonomy.

Runs when the Investigator agent errors out, so the ticket still gets a basic
category/priority instead of a blank panel.
"""
from __future__ import annotations

from pydantic import BaseModel, Field

from .. import config
from ..models import Ticket
from ..schemas import CATEGORIES
from . import client as ai_client


class TriageResult(BaseModel):
    category: str
    priority: str = Field(pattern="^P[1-4]$")
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str


PROMPT = f"""Classify this IT support ticket.
Categories (choose exactly one): {", ".join(CATEGORIES)}.
Priority: P1 critical/many users, P2 team or exec degraded, P3 single user impaired, P4 minor."""


def fallback_triage(ticket: Ticket) -> dict:
    resp = ai_client.client().beta.chat.completions.parse(
        model=config.CHAT_MODEL,
        messages=[
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": f"{ticket.summary}\n{ticket.description}"},
        ],
        response_format=TriageResult,
    )
    result = resp.choices[0].message.parsed
    if result.category not in CATEGORIES:
        result.category = "Laptop / Endpoint"
        result.confidence = min(result.confidence, 0.3)
    return {
        "category": result.category,
        "priority": result.priority,
        "confidence": result.confidence,
        "reasoning": result.reasoning,
        "probable_root_cause": "Not investigated (fallback mode - agent unavailable).",
        "fix_steps": ["Review the ticket manually; automated investigation was unavailable."],
        "kb_citations": [],
        "duplicate_ticket_ids": [],
        "needs_human": True,
        "moves_used": 0,
        "fallback": True,
    }
