from pydantic import BaseModel, EmailStr
from datetime import datetime
from typing import Optional


# ── Auth ──
class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    login: str  # username or email
    password: str


# ── User ──
class UserCreate(BaseModel):
    username: str  # Required
    full_name: str
    password: str
    email: Optional[str] = None  # Optional
    role: str = "viewer"
    org_id: Optional[str] = None
    department_id: Optional[str] = None
    preferred_language: str = "fr"


class UserOut(BaseModel):
    id: str
    username: str
    email: Optional[str]
    full_name: str
    role: str
    org_id: Optional[str]
    department_id: Optional[str]
    is_active: bool
    is_online: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Organization ──
class OrgCreate(BaseModel):
    name: str
    slug: str
    settings: dict = {}


class OrgOut(BaseModel):
    id: str
    name: str
    slug: str
    settings: dict
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Department ──
class DeptCreate(BaseModel):
    name: str
    org_id: str
    settings: dict = {}


class DeptOut(BaseModel):
    id: str
    name: str
    org_id: str
    settings: dict
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Knowledge Base ──
class KBCreate(BaseModel):
    name: str
    org_id: str
    department_id: Optional[str] = None
    language: str = "fr"


class KBOut(BaseModel):
    id: str
    name: str
    org_id: str
    language: str
    document_count: int = 0
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Widget ──
class WidgetCreate(BaseModel):
    name: str
    org_id: str
    department_id: Optional[str] = None
    settings: dict = {}
    domains_allowlist: list[str] = []


class WidgetOut(BaseModel):
    id: str
    name: str
    org_id: str
    widget_key: str
    settings: dict
    is_active: bool
    domains_allowlist: list
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Chat ──
class ChatRequest(BaseModel):
    widget_key: str
    visitor_id: str
    visitor_name: Optional[str] = "Visiteur"
    message: str
    language: str = "fr"
    conversation_id: Optional[str] = None


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    sources: list[dict] = []
    status: str


class AgentReply(BaseModel):
    conversation_id: str
    message: str
