"""CRM schemas"""
from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional


# ── Contact ──
class ContactCreate(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None
    full_name: Optional[str] = None
    company: Optional[str] = None
    avatar_url: Optional[str] = None
    metadata_: Optional[dict] = {}
    tags: list[str] = []
    notes: Optional[str] = None
    visitor_id: Optional[str] = None


class ContactUpdate(BaseModel):
    email: Optional[str] = None
    phone: Optional[str] = None
    full_name: Optional[str] = None
    company: Optional[str] = None
    tags: Optional[list[str]] = None
    notes: Optional[str] = None
    metadata_: Optional[dict] = None


class ContactOut(BaseModel):
    id: str
    org_id: str
    email: Optional[str]
    phone: Optional[str]
    full_name: Optional[str]
    company: Optional[str]
    avatar_url: Optional[str]
    tags: list
    source: str
    visitor_id: Optional[str]
    notes: Optional[str]
    ticket_count: int = 0
    last_activity: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Ticket ──
class TicketCreate(BaseModel):
    contact_id: Optional[str] = None
    email: Optional[str] = None  # create contact on-the-fly
    full_name: Optional[str] = None
    subject: str
    description: Optional[str] = None
    priority: str = "medium"
    category: str = "support"
    department_id: Optional[str] = None
    tags: list[str] = []
    source_conversation_id: Optional[str] = None


class TicketUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    category: Optional[str] = None
    assigned_agent_id: Optional[str] = None
    department_id: Optional[str] = None
    subject: Optional[str] = None
    tags: Optional[list[str]] = None


class TicketOut(BaseModel):
    id: str
    org_id: str
    contact_id: Optional[str]
    contact_name: Optional[str] = None
    contact_email: Optional[str] = None
    assigned_agent_id: Optional[str]
    assigned_agent_name: Optional[str] = None
    department_id: Optional[str]
    subject: str
    description: Optional[str]
    status: str
    priority: str
    category: str
    tags: list
    source: str
    source_conversation_id: Optional[str]
    reply_count: int = 0
    first_response_at: Optional[datetime]
    resolved_at: Optional[datetime]
    closed_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ── Ticket Reply ──
class TicketReplyCreate(BaseModel):
    ticket_id: str
    content: str
    author_type: str = "agent"  # agent or customer
    attachments: list[dict] = []


class TicketReplyOut(BaseModel):
    id: str
    ticket_id: str
    author_id: Optional[str]
    author_name: Optional[str] = None
    author_type: str
    content: str
    attachments: list
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Internal Note ──
class TicketNoteCreate(BaseModel):
    ticket_id: str
    content: str


class TicketNoteOut(BaseModel):
    id: str
    ticket_id: str
    author_id: Optional[str]
    author_name: Optional[str] = None
    content: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Activity ──
class ActivityOut(BaseModel):
    id: str
    activity_type: str
    description: Optional[str]
    metadata_: Optional[dict]
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Pipeline Stats ──
class PipelineStats(BaseModel):
    open: int = 0
    in_progress: int = 0
    waiting_customer: int = 0
    resolved: int = 0
    closed: int = 0
    total: int = 0
    avg_resolution_hours: float = 0.0
