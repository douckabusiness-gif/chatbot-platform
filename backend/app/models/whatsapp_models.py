"""WhatsApp Channel model: stores org WhatsApp configs"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, JSON
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base


def new_uuid():
    return str(uuid.uuid4())


class WhatsAppConfig(Base):
    __tablename__ = "whatsapp_configs"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, unique=True)
    phone_number_id = Column(String(100), nullable=False)
    phone_number = Column(String(30), nullable=False)  # E.g. +221781234567
    business_id = Column(String(100), nullable=True)
    access_token = Column(String(500), nullable=False)
    verify_token = Column(String(100), nullable=False)
    webhook_url = Column(String(500), nullable=True)
    is_active = Column(Boolean, default=True)
    auto_reply_enabled = Column(Boolean, default=True)
    welcome_message = Column(String(500), nullable=True)
    settings = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class WhatsAppConversation(Base):
    """Links a WhatsApp user to our internal conversation."""
    __tablename__ = "whatsapp_conversations"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    wa_phone_number = Column(String(30), nullable=False)
    wa_profile_name = Column(String(255), nullable=True)
    conversation_id = Column(UUID(as_uuid=False), ForeignKey("conversations.id"), nullable=True)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
