#!/usr/bin/env python3
"""
Setup script: creates initial super admin and seed data.
Usage: python scripts/setup.py
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.core.database import async_session, Base, engine
from app.models.models import Organization, Department, User, UserRole, KnowledgeBase, Widget
from app.core.security import hash_password
from sqlalchemy import select


async def setup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as db:
        # Check if already setup
        result = await db.execute(select(User).where(User.role == UserRole.SUPER_ADMIN))
        if result.scalar_one_or_none():
            print("✅ Déjà initialisé (super admin existe).")
            return

        # Create default organization
        org = Organization(
            name="Organisation Démo",
            slug="demo",
            settings={"default_language": "fr", "timezone": "Asia/Shanghai"},
        )
        db.add(org)
        await db.flush()

        # Create departments
        support = Department(name="Support Client", org_id=org.id)
        tech = Department(name="Technique", org_id=org.id)
        commercial = Department(name="Commercial", org_id=org.id)
        db.add_all([support, tech, commercial])
        await db.flush()

        # Super admin
        super_admin = User(
            username="admin",
            email="admin@chatbot.local",
            full_name="Super Admin",
            hashed_password=hash_password("Admin123!"),
            role=UserRole.SUPER_ADMIN,
            org_id=None,
            is_active=True,
        )
        db.add(super_admin)

        # Org admin
        org_admin = User(
            username="orgadmin",
            email="orgadmin@chatbot.local",
            full_name="Admin Organisation",
            hashed_password=hash_password("Admin123!"),
            role=UserRole.ORG_ADMIN,
            org_id=org.id,
            is_active=True,
        )
        db.add(org_admin)

        # Agent
        agent = User(
            username="agent",
            email="agent@chatbot.local",
            full_name="Agent Support",
            hashed_password=hash_password("Agent123!"),
            role=UserRole.AGENT,
            org_id=org.id,
            department_id=support.id,
            is_active=True,
        )
        db.add(agent)

        # Knowledge base
        kb = KnowledgeBase(
            name="FAQ Démo",
            org_id=org.id,
            department_id=support.id,
            language="fr",
        )
        db.add(kb)
        await db.flush()

        # Widget
        widget = Widget(
            name="Widget Démo",
            org_id=org.id,
            department_id=support.id,
            settings={
                "greeting": "Bonjour ! Comment puis-je vous aider ?",
                "color": "#2563eb",
                "position": "bottom-right",
            },
            domains_allowlist=["*"],
        )
        db.add(widget)

        await db.commit()

        print("✅ Setup terminé !")
        print("=" * 50)
        print(f"Super Admin : admin@chatbot.local / Admin123!")
        print(f"Org Admin   : orgadmin@chatbot.local / Admin123!")
        print(f"Agent       : agent@chatbot.local / Agent123!")
        print(f"Widget Key  : {widget.widget_key}")
        print(f"Org ID      : {org.id}")
        print("=" * 50)


if __name__ == "__main__":
    asyncio.run(setup())
