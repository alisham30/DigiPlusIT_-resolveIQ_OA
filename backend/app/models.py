"""SQLAlchemy models: tickets, KB articles, comments, agent trace, SLA breaches."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    summary: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="open")  # open | in_progress | resolved | closed
    priority: Mapped[str | None] = mapped_column(String(2), nullable=True)  # P1..P4
    category: Mapped[str | None] = mapped_column(String(60), nullable=True)
    channel: Mapped[str] = mapped_column(String(20), default="portal")
    requester_department: Mapped[str | None] = mapped_column(String(60), nullable=True)
    affected_service: Mapped[str | None] = mapped_column(String(60), nullable=True)
    assigned_agent: Mapped[str | None] = mapped_column(String(60), nullable=True)
    escalated: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(String(10), default="user")  # user | seed

    resolution_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # AI results
    analysis_status: Mapped[str] = mapped_column(String(12), default="pending")
    # pending | running | done | fallback | failed | skipped
    analysis_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    embedding_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    comments: Mapped[list[Comment]] = relationship(back_populates="ticket", cascade="all, delete-orphan")
    events: Mapped[list[AgentEvent]] = relationship(back_populates="ticket", cascade="all, delete-orphan")

    @property
    def analysis(self) -> dict | None:
        return json.loads(self.analysis_json) if self.analysis_json else None

    @property
    def embedding(self) -> list[float] | None:
        return json.loads(self.embedding_json) if self.embedding_json else None


class Comment(Base):
    __tablename__ = "comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    author: Mapped[str] = mapped_column(String(60), default="system")
    body: Mapped[str] = mapped_column(Text)

    ticket: Mapped[Ticket] = relationship(back_populates="comments")


class KBArticle(Base):
    __tablename__ = "kb_articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    title: Mapped[str] = mapped_column(String(200))
    symptom: Mapped[str] = mapped_column(Text)
    root_cause: Mapped[str] = mapped_column(Text)
    fix_steps_json: Mapped[str] = mapped_column(Text, default="[]")
    category: Mapped[str | None] = mapped_column(String(60), nullable=True)
    source_ticket_ids_json: Mapped[str] = mapped_column(Text, default="[]")
    created_from: Mapped[str] = mapped_column(String(12), default="distiller")  # distiller | resolution
    embedding_json: Mapped[str | None] = mapped_column(Text, nullable=True)

    @property
    def fix_steps(self) -> list[str]:
        return json.loads(self.fix_steps_json)

    @property
    def source_ticket_ids(self) -> list[int]:
        return json.loads(self.source_ticket_ids_json)

    @property
    def embedding(self) -> list[float] | None:
        return json.loads(self.embedding_json) if self.embedding_json else None


class AgentEvent(Base):
    """Persisted trace of every agent decision, powers the live activity feed."""

    __tablename__ = "agent_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    kind: Mapped[str] = mapped_column(String(20))  # status | tool_call | tool_result | error
    payload_json: Mapped[str] = mapped_column(Text, default="{}")

    ticket: Mapped[Ticket] = relationship(back_populates="events")

    @property
    def payload(self) -> dict:
        return json.loads(self.payload_json)


class SlaBreach(Base):
    __tablename__ = "sla_breaches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ticket_id: Mapped[int] = mapped_column(Integer, index=True)
    breached_by_minutes: Mapped[float | None] = mapped_column(Float, nullable=True)


class SupportAgent(Base):
    __tablename__ = "support_agents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
