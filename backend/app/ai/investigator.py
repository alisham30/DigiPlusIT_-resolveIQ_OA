"""The Investigator agent.

Given a fresh ticket it chooses its own investigation path using a tool belt
(knowledge-base search, similar tickets, old comments, duplicate check), then
must exit through submit_analysis — a strictly validated schema. Autonomy in
the middle, hard contracts at the boundaries:

- at most MAX_AGENT_MOVES tool calls, then submission is forced
- the final answer must validate against AnalysisResult (their 8 categories,
  P1-P4, confidence bounds)
- every cited KB article must actually have been retrieved during this run
- any failure falls back to a single-call triage; ticket creation is never blocked
"""
from __future__ import annotations

import json

from pydantic import BaseModel, Field, ValidationError

from .. import config
from ..db import SessionLocal
from ..models import Ticket
from ..schemas import CATEGORIES
from . import client as ai_client
from . import events, tools
from .client import AIUnavailable
from .fallback import fallback_triage

SYSTEM_PROMPT = f"""You are the Investigator, an IT service desk analysis agent.
You receive one support ticket. Investigate it with your tools, then call
submit_analysis exactly once with your conclusions.

Rules:
- Categories are exactly: {", ".join(CATEGORIES)}.
- Priority: P1 = critical outage / many users or security incident, P2 = badly degraded work for a team or exec, P3 = single user impaired, P4 = minor or cosmetic.
- Ground your fix plan in what you retrieved. Only cite KB article ids you actually saw in search_kb results. If nothing relevant was found, say so and set confidence low.
- Be efficient: an obvious ticket needs 1-2 tool calls, a strange one more.
- Never invent ticket ids, article ids, or facts."""


class AnalysisResult(BaseModel):
    """The schema gate: the only way the agent can deliver its answer."""

    category: str = Field(description=f"One of: {', '.join(CATEGORIES)}")
    priority: str = Field(pattern="^P[1-4]$")
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(min_length=10, max_length=1500)
    probable_root_cause: str = Field(min_length=5, max_length=1500)
    fix_steps: list[str] = Field(min_length=1, max_length=10)
    kb_citations: list[int] = Field(default_factory=list, description="Ids of KB articles the plan is based on")
    duplicate_ticket_ids: list[int] = Field(default_factory=list)

    def validate_business_rules(self, retrieved_kb_ids: set[int]) -> AnalysisResult:
        if self.category not in CATEGORIES:
            raise ValueError(f"unknown category {self.category!r}")
        bogus = [c for c in self.kb_citations if c not in retrieved_kb_ids]
        if bogus:
            raise ValueError(f"cited KB articles never retrieved: {bogus}")
        return self


SUBMIT_TOOL = {
    "type": "function",
    "function": {
        "name": "submit_analysis",
        "description": "Deliver your final analysis. Call exactly once, when your investigation is complete.",
        "parameters": AnalysisResult.model_json_schema(),
    },
}


def _ticket_prompt(ticket: Ticket) -> str:
    return (
        f"Ticket #{ticket.id}\n"
        f"Summary: {ticket.summary}\n"
        f"Description: {ticket.description}\n"
        f"Channel: {ticket.channel} | Department: {ticket.requester_department or 'unknown'}"
        f" | Affected service: {ticket.affected_service or 'unknown'}"
    )


def _run_tool(db, ticket: Ticket, name: str, args: dict, retrieved_kb_ids: set[int]) -> object:
    if name == "search_kb":
        result = tools.tool_search_kb(db, args["query"])
        retrieved_kb_ids.update(r["article_id"] for r in result if "article_id" in r)
        return result or [{"note": "no KB articles found"}]
    if name == "find_similar_tickets":
        return tools.tool_find_similar_tickets(db, args["query"], exclude_id=ticket.id)
    if name == "read_ticket_comments":
        return tools.tool_read_ticket_comments(db, int(args["ticket_id"]))
    if name == "check_open_duplicates":
        return tools.tool_check_open_duplicates(db, ticket)
    return {"error": f"unknown tool {name}"}


def run_analysis(ticket_id: int) -> None:
    """Entry point, executed in a background thread after ticket creation."""
    db = SessionLocal()
    try:
        ticket = db.get(Ticket, ticket_id)
        if ticket is None:
            return
        ticket.analysis_status = "running"
        db.commit()
        events.emit(db, ticket_id, "status", {"text": "Investigation started"})

        try:
            if ticket.embedding_json is None:
                ticket.embedding_json = json.dumps(ai_client.embed_one(f"{ticket.summary}\n{ticket.description}"))
                db.commit()
                events.emit(db, ticket_id, "status", {"text": "Ticket embedded for semantic search"})
            analysis = _agent_loop(db, ticket)
            ticket.analysis_json = json.dumps(analysis)
            ticket.analysis_status = "done"
            if ticket.priority is None:
                ticket.priority = analysis["priority"]
            if ticket.category is None:
                ticket.category = analysis["category"]
            db.commit()
            events.emit(db, ticket_id, "status", {"text": "Analysis complete", "final": True})
        except AIUnavailable:
            ticket.analysis_status = "skipped"
            db.commit()
            events.emit(db, ticket_id, "error", {"text": "AI not configured; analysis skipped", "final": True})
        except Exception as exc:  # agent failed -> deterministic fallback
            events.emit(db, ticket_id, "error", {"text": f"Agent failed ({type(exc).__name__}); using fallback triage"})
            try:
                analysis = fallback_triage(ticket)
                ticket.analysis_json = json.dumps(analysis)
                ticket.analysis_status = "fallback"
                if ticket.priority is None:
                    ticket.priority = analysis["priority"]
                if ticket.category is None:
                    ticket.category = analysis["category"]
                db.commit()
                events.emit(db, ticket_id, "status", {"text": "Fallback triage complete", "final": True})
            except Exception:
                ticket.analysis_status = "failed"
                db.commit()
                events.emit(db, ticket_id, "error", {"text": "Analysis failed", "final": True})
    finally:
        db.close()


def _agent_loop(db, ticket: Ticket) -> dict:
    retrieved_kb_ids: set[int] = set()
    messages: list[dict] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _ticket_prompt(ticket)},
    ]
    tool_defs = tools.INVESTIGATOR_TOOLS + [SUBMIT_TOOL]
    moves = 0

    while True:
        force_submit = moves >= config.MAX_AGENT_MOVES
        resp = ai_client.client().chat.completions.create(
            model=config.CHAT_MODEL,
            messages=messages,
            tools=tool_defs,
            tool_choice=(
                {"type": "function", "function": {"name": "submit_analysis"}} if force_submit else "auto"
            ),
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            # Model answered in prose instead of submitting; push it to the gate.
            messages.append({"role": "assistant", "content": msg.content or ""})
            messages.append({"role": "user", "content": "Call submit_analysis now with your final conclusions."})
            moves = config.MAX_AGENT_MOVES
            continue

        messages.append(
            {"role": "assistant", "content": msg.content, "tool_calls": [tc.model_dump() for tc in msg.tool_calls]}
        )
        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                args = {}

            if name == "submit_analysis":
                try:
                    result = AnalysisResult.model_validate(args).validate_business_rules(retrieved_kb_ids)
                except (ValidationError, ValueError) as e:
                    events.emit(db, ticket.id, "status", {"text": "Submission rejected by schema gate, retrying"})
                    messages.append(
                        {"role": "tool", "tool_call_id": tc.id,
                         "content": f"Rejected: {e}. Fix these problems and call submit_analysis again."}
                    )
                    moves += 1
                    continue
                analysis = result.model_dump()
                analysis["needs_human"] = (
                    result.confidence < config.LOW_CONFIDENCE_THRESHOLD or not result.kb_citations
                )
                analysis["moves_used"] = moves
                events.emit(db, ticket.id, "tool_call", {
                    "tool": "submit_analysis",
                    "text": f"Submitted: {result.category}, {result.priority}, confidence {result.confidence:.2f}",
                })
                return analysis

            moves += 1
            events.emit(db, ticket.id, "tool_call", {"tool": name, "args": args, "text": _describe(name, args)})
            result = _run_tool(db, ticket, name, args, retrieved_kb_ids)
            events.emit(db, ticket.id, "tool_result", {"tool": name, "summary": _summarize(name, result)})
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(result)[:8000]})


def _describe(name: str, args: dict) -> str:
    if name == "search_kb":
        return f'Searching knowledge base for "{args.get("query", "")}"'
    if name == "find_similar_tickets":
        return f'Looking for similar past tickets: "{args.get("query", "")}"'
    if name == "read_ticket_comments":
        return f"Reading work notes of ticket #{args.get('ticket_id')}"
    if name == "check_open_duplicates":
        return "Checking open tickets for duplicates"
    return name


def _summarize(name: str, result: object) -> str:
    if isinstance(result, list) and result and isinstance(result[0], dict):
        if "note" in result[0]:
            return str(result[0]["note"])
        if name == "search_kb":
            best = result[0]
            return f"{len(result)} articles, best: \"{best['title']}\" ({best['similarity']:.0%} match)"
        if name == "find_similar_tickets":
            best = result[0]
            return f"{len(result)} tickets, best: #{best['ticket_id']} ({best['similarity']:.0%} match)"
        if name == "check_open_duplicates":
            dups = [r for r in result if r.get("likely_duplicate")]
            return f"{len(dups)} likely duplicate(s) found" if dups else "no likely duplicates"
        if name == "read_ticket_comments":
            return f"{len(result)} work notes read"
    return "done"
