import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text, Integer, JSON, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
import enum


def new_uuid() -> str:
    return str(uuid.uuid4())


class UserRole(str, enum.Enum):
    SUPER_ADMIN = "super_admin"
    ORG_ADMIN = "org_admin"
    DEPARTMENT_HEAD = "department_head"
    AGENT = "agent"
    VIEWER = "viewer"


class ConversationStatus(str, enum.Enum):
    ACTIVE = "active"
    WAITING_HUMAN = "waiting_human"
    WITH_HUMAN = "with_human"
    RESOLVED = "resolved"
    CLOSED = "closed"


# ── Organization (multi-tenant) ──
class Organization(Base):
    __tablename__ = "organizations"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    name = Column(String(255), nullable=False, unique=True)
    slug = Column(String(100), nullable=False, unique=True)
    settings = Column(JSON, default=dict)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    departments = relationship("Department", back_populates="organization", cascade="all, delete-orphan")
    users = relationship("User", back_populates="organization")
    knowledge_bases = relationship("KnowledgeBase", back_populates="organization", cascade="all, delete-orphan")
    widgets = relationship("Widget", back_populates="organization", cascade="all, delete-orphan")


# ── Department ──
class Department(Base):
    __tablename__ = "departments"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    name = Column(String(255), nullable=False)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    settings = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)

    organization = relationship("Organization", back_populates="departments")
    users = relationship("User", back_populates="department")
    knowledge_bases = relationship("KnowledgeBase", back_populates="department")
    widgets = relationship("Widget", back_populates="department")


# ── User ──
class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    username = Column(String(100), nullable=False, unique=True)  # NEW: required for login
    email = Column(String(320), nullable=True, unique=True)  # Now optional
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(SAEnum(UserRole), default=UserRole.VIEWER, nullable=False)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=True)
    department_id = Column(UUID(as_uuid=False), ForeignKey("departments.id"), nullable=True)
    is_active = Column(Boolean, default=True)
    is_online = Column(Boolean, default=False)
    preferred_language = Column(String(10), default="fr")
    created_at = Column(DateTime, default=datetime.utcnow)
    last_seen = Column(DateTime, default=datetime.utcnow)

    organization = relationship("Organization", back_populates="users")
    department = relationship("Department", back_populates="users")
    conversations = relationship("Conversation", back_populates="assigned_agent")


# ── Knowledge Base ──
class KnowledgeBase(Base):
    __tablename__ = "knowledge_bases"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    name = Column(String(255), nullable=False)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    department_id = Column(UUID(as_uuid=False), ForeignKey("departments.id"), nullable=True)
    language = Column(String(10), default="fr")
    created_at = Column(DateTime, default=datetime.utcnow)

    organization = relationship("Organization", back_populates="knowledge_bases")
    department = relationship("Department", back_populates="knowledge_bases")
    documents = relationship("Document", back_populates="knowledge_base", cascade="all, delete-orphan")


# ── Document ──
class Document(Base):
    __tablename__ = "documents"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    kb_id = Column(UUID(as_uuid=False), ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False)
    filename = Column(String(500), nullable=False)
    file_type = Column(String(50))
    file_size = Column(Integer)
    chunk_count = Column(Integer, default=0)
    status = Column(String(50), default="pending")  # pending, processing, ready, error
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    knowledge_base = relationship("KnowledgeBase", back_populates="documents")


# ── Widget ──
class Widget(Base):
    __tablename__ = "widgets"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    name = Column(String(255), nullable=False)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    department_id = Column(UUID(as_uuid=False), ForeignKey("departments.id"), nullable=True)
    widget_key = Column(String(128), unique=True, nullable=False, default=lambda: str(uuid.uuid4())[:12])
    settings = Column(JSON, default=dict)  # colors, logo, greeting, languages, etc.
    is_active = Column(Boolean, default=True)
    domains_allowlist = Column(JSON, default=list)  # allowed embed domains
    created_at = Column(DateTime, default=datetime.utcnow)

    organization = relationship("Organization", back_populates="widgets")
    department = relationship("Department", back_populates="widgets")
    conversations = relationship("Conversation", back_populates="widget")


# ── Conversation ──
class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    widget_id = Column(UUID(as_uuid=False), ForeignKey("widgets.id"), nullable=False)
    visitor_id = Column(String(255))
    visitor_name = Column(String(255))
    visitor_language = Column(String(10), default="fr")
    status = Column(SAEnum(ConversationStatus), default=ConversationStatus.ACTIVE)
    assigned_agent_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    widget = relationship("Widget", back_populates="conversations")
    assigned_agent = relationship("User", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", order_by="Message.created_at")


# ── Message ──
class Message(Base):
    __tablename__ = "messages"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    conversation_id = Column(UUID(as_uuid=False), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    sender_type = Column(String(20), nullable=False)  # visitor, bot, agent
    sender_id = Column(UUID(as_uuid=False), nullable=True)
    content = Column(Text, nullable=False)
    sources = Column(JSON, default=list)  # RAG document sources
    created_at = Column(DateTime, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="messages")
