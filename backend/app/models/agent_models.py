"""AI Agent Config model — admins create & configure AI agents"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, JSON, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base


def new_uuid():
    return str(uuid.uuid4())


class AIAgent(Base):
    """An AI agent configuration created by an admin."""
    __tablename__ = "ai_agents"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    department_id = Column(UUID(as_uuid=False), ForeignKey("departments.id"), nullable=True)
    widget_id = Column(UUID(as_uuid=False), ForeignKey("widgets.id"), nullable=True)  # Bind to specific widget

    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    persona = Column(Text, nullable=False)  # System prompt / personality

    # Capabilities
    tools = Column(JSON, default=lambda: ["search_knowledge_base", "transfer_to_human"])
    kb_ids = Column(JSON, default=list)  # Which KBs this agent can access
    language = Column(String(10), default="fr")

    # Behavior
    is_active = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)  # Default agent for org
    auto_handoff = Column(Boolean, default=True)  # Auto-transfer to human when stuck
    handoff_threshold = Column(String(10), default="medium")  # When to handoff: always, low, medium, high, never

    # Routing
    trigger_keywords = Column(JSON, default=list)  # Keywords that route to this agent
    priority = Column(Integer, default=0)

    settings = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
