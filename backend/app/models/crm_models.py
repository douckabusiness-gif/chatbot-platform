"""CRM models: Contacts, Tickets, Pipeline"""
import enum
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text, Integer, JSON, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base


def new_uuid() -> str:
    return str(uuid.uuid4())


class TicketStatus(str, enum.Enum):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING_CUSTOMER = "waiting_customer"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketPriority(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TicketCategory(str, enum.Enum):
    SUPPORT = "support"
    BILLING = "billing"
    SALES = "sales"
    TECHNICAL = "technical"
    OTHER = "other"


# ── Contact ──
class Contact(Base):
    __tablename__ = "crm_contacts"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    email = Column(String(320), nullable=True)
    phone = Column(String(50), nullable=True)
    full_name = Column(String(255), nullable=True)
    company = Column(String(255), nullable=True)
    avatar_url = Column(String(500), nullable=True)
    metadata_ = Column("metadata", JSON, default=dict)  # custom fields
    tags = Column(JSON, default=list)
    source = Column(String(50), default="widget")  # widget, import, manual, api
    visitor_id = Column(String(255), nullable=True)  # link to widget visitor
    notes = Column(Text, nullable=True)

    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    organization = relationship("Organization")
    tickets = relationship("Ticket", back_populates="contact", cascade="all, delete-orphan")
    conversations = relationship("Conversation", 
        primaryjoin="Contact.visitor_id == foreign(Conversation.visitor_id)",
        viewonly=True)


# ── Ticket ──
class Ticket(Base):
    __tablename__ = "crm_tickets"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    contact_id = Column(UUID(as_uuid=False), ForeignKey("crm_contacts.id", ondelete="SET NULL"), nullable=True)
    assigned_agent_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)
    department_id = Column(UUID(as_uuid=False), ForeignKey("departments.id"), nullable=True)

    subject = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    status = Column(SAEnum(TicketStatus), default=TicketStatus.OPEN)
    priority = Column(SAEnum(TicketPriority), default=TicketPriority.MEDIUM)
    category = Column(SAEnum(TicketCategory), default=TicketCategory.SUPPORT)
    tags = Column(JSON, default=list)

    source = Column(String(50), default="widget")  # widget, email, phone, manual
    source_conversation_id = Column(UUID(as_uuid=False), nullable=True)  # linked chat conv

    first_response_at = Column(DateTime, nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    closed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    organization = relationship("Organization")
    contact = relationship("Contact", back_populates="tickets")
    assigned_agent = relationship("User")
    department = relationship("Department")
    replies = relationship("TicketReply", back_populates="ticket", order_by="TicketReply.created_at")
    internal_notes = relationship("TicketNote", back_populates="ticket", order_by="TicketNote.created_at")


# ── Ticket Reply (public, visible to customer) ──
class TicketReply(Base):
    __tablename__ = "crm_ticket_replies"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    ticket_id = Column(UUID(as_uuid=False), ForeignKey("crm_tickets.id", ondelete="CASCADE"), nullable=False)
    author_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)
    author_type = Column(String(20), nullable=False)  # agent, customer, system
    content = Column(Text, nullable=False)
    attachments = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)

    ticket = relationship("Ticket", back_populates="replies")
    author = relationship("User")


# ── Ticket Internal Note (private, agent-only) ──
class TicketNote(Base):
    __tablename__ = "crm_ticket_notes"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    ticket_id = Column(UUID(as_uuid=False), ForeignKey("crm_tickets.id", ondelete="CASCADE"), nullable=False)
    author_id = Column(UUID(as_uuid=False), ForeignKey("users.id"), nullable=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    ticket = relationship("Ticket", back_populates="internal_notes")
    author = relationship("User")


# ── Contact Activity Log ──
class ContactActivity(Base):
    __tablename__ = "crm_contact_activities"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    contact_id = Column(UUID(as_uuid=False), ForeignKey("crm_contacts.id", ondelete="CASCADE"), nullable=False)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    activity_type = Column(String(50), nullable=False)  # chat_started, ticket_created, note_added, email_sent, call_logged
    description = Column(Text, nullable=True)
    metadata_ = Column("metadata", JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
