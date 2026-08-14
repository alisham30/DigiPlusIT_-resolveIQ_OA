"""Copilot chat agent: answers the engineer with real data and can act.

Same tool belt as the Investigator plus write-actions (update priority, add a
note). The model decides which tools to call; every write is recorded as a
comment so actions stay auditable.
"""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from .. import config
from ..models import Comment, Ticket
from . import client as ai_client
from . import tools

MAX_CHAT_MOVES = 6

SYSTEM_PROMPT = """You are the support copilot for an IT service desk engineer, embedded on one ticket's page.
Answer questions using your tools - never invent tickets, articles, or facts. If a search returns nothing relevant, say so.
You may update the ticket's priority or add a work note when the engineer asks you to.
Keep answers short and practical. Plain text only, no markdown headers."""

WRITE_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "update_priority",
            "description": "Change this ticket's priority (P1-P4). Use only when the engineer asks for it.",
            "parameters": {
                "type": "object",
                "properties": {
                    "priority": {"type": "string", "enum": ["P1", "P2", "P3", "P4"]},
                    "reason": {"type": "string"},
                },
                "required": ["priority", "reason"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add_note",
            "description": "Add a work note to this ticket.",
            "parameters": {
                "type": "object",
                "properties": {"body": {"type": "string"}},
                "required": ["body"],
            },
        },
    },
]


def run_chat(db: Session, ticket: Ticket, history: list[dict]) -> dict:
    """Run the chat agent loop. Returns {reply, actions} where actions lists
    every write performed so the UI can refresh."""
    context = (
        f"Current ticket #{ticket.id}: {ticket.summary}\n{ticket.description}\n"
        f"Status: {ticket.status} | Priority: {ticket.priority or 'unset'} | Category: {ticket.category or 'unset'}"
    )
    messages = [{"role": "system", "content": SYSTEM_PROMPT + "\n\n" + context}] + history
    tool_defs = tools.INVESTIGATOR_TOOLS + WRITE_TOOLS
    actions: list[str] = []

    for _ in range(MAX_CHAT_MOVES):
        resp = ai_client.client().chat.completions.create(
            model=config.CHAT_MODEL, messages=messages, tools=tool_defs
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return {"reply": msg.content or "", "actions": actions}

        messages.append(
            {"role": "assistant", "content": msg.content, "tool_calls": [tc.model_dump() for tc in msg.tool_calls]}
        )
        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}
            result = _run_tool(db, ticket, name, args, actions)
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)[:8000]})

    return {"reply": "I could not finish that request within my step limit - please try a simpler question.", "actions": actions}


def _run_tool(db: Session, ticket: Ticket, name: str, args: dict, actions: list[str]) -> object:
    if name == "search_kb":
        return tools.tool_search_kb(db, args.get("query", "")) or [{"note": "no KB articles found"}]
    if name == "find_similar_tickets":
        return tools.tool_find_similar_tickets(db, args.get("query", ""), exclude_id=ticket.id)
    if name == "read_ticket_comments":
        return tools.tool_read_ticket_comments(db, int(args.get("ticket_id", 0)))
    if name == "check_open_duplicates":
        return tools.tool_check_open_duplicates(db, ticket)
    if name == "update_priority":
        old = ticket.priority
        ticket.priority = args["priority"]
        db.add(Comment(ticket_id=ticket.id, author="copilot",
                       body=f"Priority changed {old or 'unset'} -> {args['priority']}: {args.get('reason', '')}"))
        db.commit()
        actions.append(f"priority set to {args['priority']}")
        return {"ok": True, "old": old, "new": args["priority"]}
    if name == "add_note":
        db.add(Comment(ticket_id=ticket.id, author="copilot", body=args["body"]))
        db.commit()
        actions.append("note added")
        return {"ok": True}
    return {"error": f"unknown tool {name}"}
