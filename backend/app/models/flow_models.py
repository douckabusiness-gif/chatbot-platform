"""Chatbot Flow Builder: no-code decision trees"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, JSON, Boolean, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base


def new_uuid():
    return str(uuid.uuid4())


class Flow(Base):
    """A conversation flow: collection of nodes and transitions."""
    __tablename__ = "flows"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    org_id = Column(UUID(as_uuid=False), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    widget_id = Column(UUID(as_uuid=False), ForeignKey("widgets.id"), nullable=True)
    name = Column(String(255), nullable=False)
    description = Column(String(1000), nullable=True)
    language = Column(String(10), default="fr")
    is_active = Column(Boolean, default=True)
    trigger_keywords = Column(JSON, default=list)  # Keywords that trigger this flow
    priority = Column(Integer, default=0)  # Higher = checked first
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    nodes = relationship("FlowNode", back_populates="flow", cascade="all, delete-orphan")


class FlowNode(Base):
    """A single node in a flow: message, question, action, or condition."""
    __tablename__ = "flow_nodes"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    flow_id = Column(UUID(as_uuid=False), ForeignKey("flows.id", ondelete="CASCADE"), nullable=False)
    type = Column(String(20), nullable=False)  # message, question, condition, action, handoff, end
    label = Column(String(255), nullable=True)  # display label
    content = Column(String(2000), nullable=True)  # message text or question
    config = Column(JSON, default=dict)  # extra config per node type
    position = Column(JSON, default=dict)  # {x, y} for visual editor
    created_at = Column(DateTime, default=datetime.utcnow)

    flow = relationship("Flow", back_populates="nodes")
    transitions = relationship("FlowTransition", back_populates="from_node", cascade="all, delete-orphan",
                               foreign_keys="FlowTransition.from_node_id")


class FlowTransition(Base):
    """A transition/edge between two nodes."""
    __tablename__ = "flow_transitions"

    id = Column(UUID(as_uuid=False), primary_key=True, default=new_uuid)
    flow_id = Column(UUID(as_uuid=False), ForeignKey("flows.id", ondelete="CASCADE"), nullable=False)
    from_node_id = Column(UUID(as_uuid=False), ForeignKey("flow_nodes.id", ondelete="CASCADE"), nullable=False)
    to_node_id = Column(UUID(as_uuid=False), ForeignKey("flow_nodes.id", ondelete="CASCADE"), nullable=True)
    label = Column(String(255), nullable=True)  # button text
    condition = Column(JSON, default=None)  # {field, operator, value} for condition nodes
    created_at = Column(DateTime, default=datetime.utcnow)

    from_node = relationship("FlowNode", back_populates="transitions", foreign_keys=[from_node_id])
