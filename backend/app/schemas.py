"""Pydantic schemas: request validation and response shapes."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator

CATEGORIES = [
    "Access Management",
    "Laptop / Endpoint",
    "Network & VPN",
    "Email & Collaboration",
    "ERP / WMS",
    "Printers & Devices",
    "Security",
    "Telephony",
]

Priority = Literal["P1", "P2", "P3", "P4"]
Status = Literal["open", "in_progress", "resolved", "closed"]
Channel = Literal["email", "chat", "portal", "phone"]

# Allowed lifecycle transitions
STATUS_TRANSITIONS: dict[str, set[str]] = {
    "open": {"in_progress", "resolved", "closed"},
    "in_progress": {"open", "resolved", "closed"},
    "resolved": {"closed", "in_progress"},
    "closed": {"in_progress"},
}


class TicketCreate(BaseModel):
    summary: str = Field(min_length=5, max_length=200)
    description: str = Field(min_length=10, max_length=5000)
    channel: Channel = "portal"
    requester_department: str | None = Field(default=None, max_length=60)
    affected_service: str | None = Field(default=None, max_length=60)

    @field_validator("summary", "description")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v.strip()


class TicketUpdate(BaseModel):
    status: Status | None = None
    priority: Priority | None = None
    category: str | None = None
    assigned_agent: str | None = Field(default=None, max_length=60)

    @field_validator("category")
    @classmethod
    def known_category(cls, v: str | None) -> str | None:
        if v is not None and v not in CATEGORIES:
            raise ValueError(f"unknown category, must be one of: {', '.join(CATEGORIES)}")
        return v


class ResolveRequest(BaseModel):
    resolution_note: str = Field(min_length=10, max_length=5000)


class CommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=5000)
    author: str = Field(default="engineer", max_length=60)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)


# ---- Response shapes ----

class CommentOut(BaseModel):
    id: int
    created_at: datetime
    author: str
    body: str

    model_config = {"from_attributes": True}


class TicketOut(BaseModel):
    id: int
    created_at: datetime
    summary: str
    description: str
    status: str
    priority: str | None
    category: str | None
    channel: str
    requester_department: str | None
    affected_service: str | None
    assigned_agent: str | None
    escalated: bool
    source: str
    resolution_note: str | None
    resolved_at: datetime | None
    analysis_status: str
    analysis: dict | None

    model_config = {"from_attributes": True}


class TicketListItem(BaseModel):
    id: int
    created_at: datetime
    summary: str
    status: str
    priority: str | None
    category: str | None
    channel: str
    source: str
    analysis_status: str

    model_config = {"from_attributes": True}


class KBArticleOut(BaseModel):
    id: int
    created_at: datetime
    title: str
    symptom: str
    root_cause: str
    fix_steps: list[str]
    category: str | None
    source_ticket_ids: list[int]
    created_from: str

    model_config = {"from_attributes": True}


class AgentEventOut(BaseModel):
    id: int
    created_at: datetime
    kind: str
    payload: dict

    model_config = {"from_attributes": True}
