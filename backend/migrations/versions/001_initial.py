"""Initial migration — all tables

Revision ID: 001_initial
Revises: 
Create Date: 2026-06-11
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Organizations ──
    op.create_table("organizations",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("slug", sa.String(100), nullable=False, unique=True),
        sa.Column("settings", postgresql.JSON, default=dict),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("created_at", sa.DateTime),
    )

    # ── Departments ──
    op.create_table("departments",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("settings", postgresql.JSON, default=dict),
        sa.Column("created_at", sa.DateTime),
    )

    # ── Users ──
    op.create_table("users",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("username", sa.String(100), nullable=False, unique=True),
        sa.Column("email", sa.String(320), nullable=True, unique=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), default="viewer"),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id"), nullable=True),
        sa.Column("department_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("departments.id"), nullable=True),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("is_online", sa.Boolean, default=False),
        sa.Column("preferred_language", sa.String(10), default="fr"),
        sa.Column("created_at", sa.DateTime),
        sa.Column("last_seen", sa.DateTime),
    )

    # ── Knowledge Bases ──
    op.create_table("knowledge_bases",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("departments.id"), nullable=True),
        sa.Column("language", sa.String(10), default="fr"),
        sa.Column("created_at", sa.DateTime),
    )

    # ── Documents ──
    op.create_table("documents",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("kb_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("knowledge_bases.id", ondelete="CASCADE"), nullable=False),
        sa.Column("filename", sa.String(500), nullable=False),
        sa.Column("file_type", sa.String(50)),
        sa.Column("file_size", sa.Integer),
        sa.Column("chunk_count", sa.Integer, default=0),
        sa.Column("status", sa.String(50), default="pending"),
        sa.Column("uploaded_at", sa.DateTime),
    )

    # ── Widgets ──
    op.create_table("widgets",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("departments.id"), nullable=True),
        sa.Column("widget_key", sa.String(128), unique=True, nullable=False),
        sa.Column("settings", postgresql.JSON, default=dict),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("domains_allowlist", postgresql.JSON, default=list),
        sa.Column("created_at", sa.DateTime),
    )

    # ── Conversations ──
    op.create_table("conversations",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("widget_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("widgets.id"), nullable=False),
        sa.Column("visitor_id", sa.String(255)),
        sa.Column("visitor_name", sa.String(255)),
        sa.Column("visitor_language", sa.String(10), default="fr"),
        sa.Column("status", sa.String(20), default="active"),
        sa.Column("assigned_agent_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    # ── Messages ──
    op.create_table("messages",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sender_type", sa.String(20), nullable=False),
        sa.Column("sender_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("sources", postgresql.JSON, default=list),
        sa.Column("created_at", sa.DateTime),
    )

    # ── CRM Contacts ──
    op.create_table("crm_contacts",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("email", sa.String(320), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("full_name", sa.String(255), nullable=True),
        sa.Column("company", sa.String(255), nullable=True),
        sa.Column("avatar_url", sa.String(500), nullable=True),
        sa.Column("metadata", postgresql.JSON, default=dict),
        sa.Column("tags", postgresql.JSON, default=list),
        sa.Column("source", sa.String(50), default="widget"),
        sa.Column("visitor_id", sa.String(255), nullable=True),
        sa.Column("notes", sa.Text, nullable=True),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    # ── CRM Tickets ──
    op.create_table("crm_tickets",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("contact_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("crm_contacts.id", ondelete="SET NULL"), nullable=True),
        sa.Column("assigned_agent_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("users.id"), nullable=True),
        sa.Column("department_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("departments.id"), nullable=True),
        sa.Column("subject", sa.String(500), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("status", sa.String(20), default="open"),
        sa.Column("priority", sa.String(20), default="medium"),
        sa.Column("category", sa.String(20), default="support"),
        sa.Column("tags", postgresql.JSON, default=list),
        sa.Column("source", sa.String(50), default="widget"),
        sa.Column("source_conversation_id", postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column("first_response_at", sa.DateTime, nullable=True),
        sa.Column("resolved_at", sa.DateTime, nullable=True),
        sa.Column("closed_at", sa.DateTime, nullable=True),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    # ── CRM Ticket Replies ──
    op.create_table("crm_ticket_replies",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("crm_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("users.id"), nullable=True),
        sa.Column("author_type", sa.String(20), nullable=False),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("attachments", postgresql.JSON, default=list),
        sa.Column("created_at", sa.DateTime),
    )

    # ── CRM Ticket Notes ──
    op.create_table("crm_ticket_notes",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("ticket_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("crm_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("author_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("users.id"), nullable=True),
        sa.Column("content", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime),
    )

    # ── CRM Contact Activities ──
    op.create_table("crm_contact_activities",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("contact_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("crm_contacts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("activity_type", sa.String(50), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("metadata", postgresql.JSON, default=dict),
        sa.Column("created_at", sa.DateTime),
    )

    # ── Feedback ──
    op.create_table("feedback",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("conversations.id"), nullable=True),
        sa.Column("widget_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("widgets.id"), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("rating", sa.String(10), nullable=False),
        sa.Column("comment", sa.Text, nullable=True),
        sa.Column("created_at", sa.DateTime),
    )

    # ── Flows ──
    op.create_table("flows",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("widget_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("widgets.id"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.String(1000), nullable=True),
        sa.Column("language", sa.String(10), default="fr"),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("trigger_keywords", postgresql.JSON, default=list),
        sa.Column("priority", sa.Integer, default=0),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    # ── Flow Nodes ──
    op.create_table("flow_nodes",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("flow_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("flows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("type", sa.String(20), nullable=False),
        sa.Column("label", sa.String(255), nullable=True),
        sa.Column("content", sa.String(2000), nullable=True),
        sa.Column("config", postgresql.JSON, default=dict),
        sa.Column("position", postgresql.JSON, default=dict),
        sa.Column("created_at", sa.DateTime),
    )

    # ── Flow Transitions ──
    op.create_table("flow_transitions",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("flow_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("flows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("from_node_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("flow_nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("to_node_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("flow_nodes.id", ondelete="CASCADE"), nullable=True),
        sa.Column("label", sa.String(255), nullable=True),
        sa.Column("condition", postgresql.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime),
    )

    # ── WhatsApp Configs ──
    op.create_table("whatsapp_configs",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("phone_number_id", sa.String(100), nullable=False),
        sa.Column("phone_number", sa.String(30), nullable=False),
        sa.Column("business_id", sa.String(100), nullable=True),
        sa.Column("access_token", sa.String(500), nullable=False),
        sa.Column("verify_token", sa.String(100), nullable=False),
        sa.Column("webhook_url", sa.String(500), nullable=True),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("auto_reply_enabled", sa.Boolean, default=True),
        sa.Column("welcome_message", sa.String(500), nullable=True),
        sa.Column("settings", postgresql.JSON, default=dict),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )

    # ── WhatsApp Conversations ──
    op.create_table("whatsapp_conversations",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("wa_phone_number", sa.String(30), nullable=False),
        sa.Column("wa_profile_name", sa.String(255), nullable=True),
        sa.Column("conversation_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("conversations.id"), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("created_at", sa.DateTime),
    )

    # ── AI Agents ──
    op.create_table("ai_agents",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("department_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("departments.id"), nullable=True),
        sa.Column("widget_id", postgresql.UUID(as_uuid=False),
                   sa.ForeignKey("widgets.id"), nullable=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("persona", sa.Text, nullable=False),
        sa.Column("tools", postgresql.JSON, default=list),
        sa.Column("kb_ids", postgresql.JSON, default=list),
        sa.Column("language", sa.String(10), default="fr"),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("is_default", sa.Boolean, default=False),
        sa.Column("auto_handoff", sa.Boolean, default=True),
        sa.Column("handoff_threshold", sa.String(10), default="medium"),
        sa.Column("trigger_keywords", postgresql.JSON, default=list),
        sa.Column("priority", sa.Integer, default=0),
        sa.Column("settings", postgresql.JSON, default=dict),
        sa.Column("created_at", sa.DateTime),
        sa.Column("updated_at", sa.DateTime),
    )


def downgrade() -> None:
    op.drop_table("ai_agents")
    op.drop_table("whatsapp_conversations")
    op.drop_table("whatsapp_configs")
    op.drop_table("flow_transitions")
    op.drop_table("flow_nodes")
    op.drop_table("flows")
    op.drop_table("feedback")
    op.drop_table("crm_contact_activities")
    op.drop_table("crm_ticket_notes")
    op.drop_table("crm_ticket_replies")
    op.drop_table("crm_tickets")
    op.drop_table("crm_contacts")
    op.drop_table("messages")
    op.drop_table("conversations")
    op.drop_table("widgets")
    op.drop_table("documents")
    op.drop_table("knowledge_bases")
    op.drop_table("users")
    op.drop_table("departments")
    op.drop_table("organizations")
