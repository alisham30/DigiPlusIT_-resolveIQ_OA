"""The agents' tool belt: real Python functions over the database.

The model never runs anything itself — it can only ask for one of these by
name; the loop executes it and feeds the JSON result back.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from .. import config
from ..models import Comment, Ticket
from . import client as ai_client
from . import vectors


def tool_search_kb(db: Session, query: str, k: int = config.RETRIEVAL_TOP_K) -> list[dict]:
    vec = ai_client.embed_one(query)
    hits = [(a, s) for a, s in vectors.search_kb(db, vec, k=k) if s >= config.SIMILARITY_FLOOR]
    if not hits:
        return [{"note": "no KB article is sufficiently similar to this query - do not invent one"}]
    return [
        {
            "article_id": a.id,
            "title": a.title,
            "symptom": a.symptom,
            "root_cause": a.root_cause,
            "fix_steps": a.fix_steps,
            "category": a.category,
            "similarity": round(score, 3),
        }
        for a, score in hits
    ]


def tool_find_similar_tickets(db: Session, query: str, exclude_id: int | None = None, k: int = 3) -> list[dict]:
    vec = ai_client.embed_one(query)
    hits = vectors.search_tickets(db, vec, k=k, statuses=("resolved", "closed"), exclude_id=exclude_id)
    hits = [(t, s) for t, s in hits if s >= config.SIMILARITY_FLOOR]
    if not hits:
        return [{"note": "no past ticket is sufficiently similar - treat this as a novel issue"}]
    return [
        {
            "ticket_id": t.id,
            "summary": t.summary,
            "category": t.category,
            "priority": t.priority,
            "status": t.status,
            "resolution_note": t.resolution_note,
            "similarity": round(score, 3),
        }
        for t, score in hits
    ]


def tool_read_ticket_comments(db: Session, ticket_id: int) -> list[dict]:
    comments = (
        db.query(Comment).filter(Comment.ticket_id == ticket_id).order_by(Comment.created_at).limit(20).all()
    )
    if not comments:
        return [{"note": f"no comments found for ticket {ticket_id}"}]
    return [{"author": c.author, "body": c.body} for c in comments]


def tool_check_open_duplicates(db: Session, ticket: Ticket) -> list[dict]:
    if not ticket.embedding:
        return [{"note": "no embedding available for this ticket"}]
    hits = vectors.search_tickets(
        db, ticket.embedding, k=3, statuses=("open", "in_progress"), exclude_id=ticket.id
    )
    dups = [
        {
            "ticket_id": t.id,
            "summary": t.summary,
            "status": t.status,
            "similarity": round(score, 3),
            "likely_duplicate": score >= config.DUPLICATE_THRESHOLD,
        }
        for t, score in hits
    ]
    return dups or [{"note": "no other open tickets to compare against"}]


# ---- OpenAI tool definitions (what the model "sees") ----

INVESTIGATOR_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_kb",
            "description": "Semantic search over the knowledge base of known problems and fixes. Returns the closest articles with similarity scores (0-1).",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "What to search for, e.g. the symptom"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_similar_tickets",
            "description": "Semantic search over past resolved tickets. Use to see how similar issues were handled before.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "read_ticket_comments",
            "description": "Read the work notes on a specific past ticket to see what the engineers actually did.",
            "parameters": {
                "type": "object",
                "properties": {"ticket_id": {"type": "integer"}},
                "required": ["ticket_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_open_duplicates",
            "description": "Compare this ticket against currently open tickets to detect duplicates.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]
