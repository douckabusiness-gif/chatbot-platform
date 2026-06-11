"""AI Agent Framework — Tool-calling agents that perform real actions.

An Agent is:
  - A persona (system prompt)
  - A set of tools (functions it can call)
  - KB access (org + department)
  - A routing logic (when to use KB vs tools vs handoff)

Architecture:
  User Message → Agent Router → [KB Search] → [Tool Calls] → [LLM] → Response
"""

import json
import inspect
from typing import Any, Callable
from dataclasses import dataclass, field


@dataclass
class Tool:
    """A tool that an AI agent can call."""
    name: str
    description: str
    parameters: dict  # JSON Schema for parameters
    handler: Callable  # Async function
    requires_confirmation: bool = False  # If True, agent asks user before executing


class AgentToolkit:
    """Registry of all available tools."""

    _tools: dict[str, Tool] = {}

    @classmethod
    def register(cls, tool: Tool):
        cls._tools[tool.name] = tool

    @classmethod
    def get_all(cls) -> list[Tool]:
        return list(cls._tools.values())

    @classmethod
    def get(cls, name: str) -> Tool | None:
        return cls._tools.get(name)

    @classmethod
    def get_tools_for_agent(cls, tool_names: list[str]) -> list[Tool]:
        """Return tools filtered by agent's allowed list."""
        return [t for name in tool_names if (t := cls._tools.get(name))]


# ── Built-in Tools ──

async def tool_search_knowledge_base(query: str, org_id: str, department_id: str = "", language: str = "fr") -> dict:
    """Search the organization's knowledge base."""
    from app.services.rag_service import search_knowledge
    sources = await search_knowledge(org_id, query, language, top_k=5, department_id=department_id or None)
    return {"found": len(sources), "sources": [{"text": s["text"][:300], "doc_id": s["doc_id"]} for s in sources]}


async def tool_create_ticket(subject: str, description: str, priority: str, org_id: str, contact_id: str = "", email: str = "") -> dict:
    """Create a CRM ticket."""
    from app.services.crm_service import create_ticket, get_or_create_contact
    from app.core.database import async_session
    async with async_session() as db:
        if email and not contact_id:
            contact = await get_or_create_contact(db, org_id, email=email, source="ai_agent")
            contact_id = contact.id
        ticket = await create_ticket(db, org_id, {
            "subject": subject,
            "description": description,
            "priority": priority,
            "contact_id": contact_id,
        })
        return {"ticket_id": ticket.id, "subject": ticket.subject, "status": ticket.status.value if ticket.status else "open"}


async def tool_search_tickets(query: str, org_id: str, contact_email: str = "") -> dict:
    """Search existing tickets for a contact or subject."""
    from app.services.crm_service import list_tickets
    from app.core.database import async_session
    async with async_session() as db:
        tickets = await list_tickets(db, org_id, search=query, limit=10)
        return {"count": len(tickets), "tickets": [{"id": t["id"], "subject": t["subject"], "status": t["status"], "priority": t["priority"]} for t in tickets]}


async def tool_get_order_status(order_id: str, customer_email: str = "") -> dict:
    """Look up an order by ID. Placeholder — integrate with real order system."""
    # Simulated order database
    mock_orders = {
        "12345": {"status": "Expédiée", "tracking": "LP-987654321", "date": "2026-06-08"},
        "67890": {"status": "En préparation", "tracking": None, "date": "2026-06-10"},
        "11111": {"status": "Livrée", "tracking": "LP-111222333", "date": "2026-06-05"},
    }

    order = mock_orders.get(order_id)
    if order:
        return {"found": True, "order_id": order_id, **order}
    return {"found": False, "order_id": order_id, "message": "Commande non trouvée. Vérifiez le numéro."}


async def tool_calculate(query: str) -> dict:
    """Perform a mathematical calculation."""
    import ast
    import operator
    safe_ops = {
        ast.Add: operator.add, ast.Sub: operator.sub,
        ast.Mult: operator.mul, ast.Div: operator.truediv,
    }
    try:
        tree = ast.parse(query, mode='eval')
        result = eval(compile(tree, '<calc>', 'eval'), {"__builtins__": {}}, {})
        return {"expression": query, "result": result}
    except Exception as e:
        return {"expression": query, "error": str(e)}


async def tool_get_datetime(timezone: str = "UTC") -> dict:
    """Get current date and time."""
    from datetime import datetime, timezone as tz
    now = datetime.now(tz.utc)
    return {"datetime": now.isoformat(), "date": now.strftime("%Y-%m-%d"), "time": now.strftime("%H:%M:%S"), "timezone": timezone}


async def tool_transfer_to_human(reason: str, priority: str = "medium") -> dict:
    """Transfer the conversation to a human agent."""
    return {"action": "transfer", "reason": reason, "priority": priority, "message": "Un agent humain va prendre le relais."}


async def tool_send_email_notification(to_email: str, subject: str, body: str, org_id: str = "") -> dict:
    """Queue an email notification. Requires SMTP configured."""
    from app.services.notification_service import send_handoff_notification
    try:
        await send_handoff_notification(to_email, "Système", subject, body[:200], org_id)
        return {"sent": True, "to": to_email}
    except Exception as e:
        return {"sent": False, "error": str(e)}


# ── Register all tools ──

def register_builtin_tools():
    AgentToolkit.register(Tool(
        name="search_knowledge_base",
        description="Cherche dans la base de connaissances de l'organisation. À utiliser pour toute question qui nécessite des informations produits, FAQ, ou documentation.",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "La question ou les mots-clés de recherche"},
                "language": {"type": "string", "description": "Langue de recherche (fr, en, ar, es)", "default": "fr"},
            },
            "required": ["query"],
        },
        handler=tool_search_knowledge_base,
    ))

    AgentToolkit.register(Tool(
        name="create_ticket",
        description="Crée un ticket dans le CRM. À utiliser quand un visiteur demande un suivi, un remboursement, ou signale un problème qui nécessite une action.",
        parameters={
            "type": "object",
            "properties": {
                "subject": {"type": "string", "description": "Sujet du ticket"},
                "description": {"type": "string", "description": "Description détaillée du problème"},
                "priority": {"type": "string", "enum": ["low", "medium", "high", "urgent"], "description": "Priorité du ticket"},
                "email": {"type": "string", "description": "Email du client"},
            },
            "required": ["subject", "description", "priority"],
        },
        handler=tool_create_ticket,
        requires_confirmation=True,
    ))

    AgentToolkit.register(Tool(
        name="search_tickets",
        description="Recherche des tickets existants pour voir l'historique d'un client.",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Numéro de ticket, email, ou mots-clés"},
            },
            "required": ["query"],
        },
        handler=tool_search_tickets,
    ))

    AgentToolkit.register(Tool(
        name="get_order_status",
        description="Vérifie le statut d'une commande par son numéro.",
        parameters={
            "type": "object",
            "properties": {
                "order_id": {"type": "string", "description": "Numéro de commande"},
            },
            "required": ["order_id"],
        },
        handler=tool_get_order_status,
    ))

    AgentToolkit.register(Tool(
        name="calculate",
        description="Effectue un calcul mathématique (ex: '100 * 1.2', '150 / 3').",
        parameters={
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "L'expression mathématique à calculer"},
            },
            "required": ["query"],
        },
        handler=tool_calculate,
    ))

    AgentToolkit.register(Tool(
        name="get_datetime",
        description="Donne la date et l'heure actuelles.",
        parameters={"type": "object", "properties": {}, "required": []},
        handler=tool_get_datetime,
    ))

    AgentToolkit.register(Tool(
        name="transfer_to_human",
        description="Transfère la conversation à un agent humain.",
        parameters={
            "type": "object",
            "properties": {
                "reason": {"type": "string", "description": "Raison du transfert"},
                "priority": {"type": "string", "enum": ["low", "medium", "high", "urgent"]},
            },
            "required": ["reason"],
        },
        handler=tool_transfer_to_human,
        requires_confirmation=True,
    ))

    AgentToolkit.register(Tool(
        name="send_email",
        description="Envoie une notification par email.",
        parameters={
            "type": "object",
            "properties": {
                "to_email": {"type": "string", "description": "Adresse email du destinataire"},
                "subject": {"type": "string", "description": "Sujet de l'email"},
                "body": {"type": "string", "description": "Corps du message"},
            },
            "required": ["to_email", "subject", "body"],
        },
        handler=tool_send_email_notification,
        requires_confirmation=True,
    ))


register_builtin_tools()
