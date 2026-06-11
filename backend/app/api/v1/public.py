"""Public widget API — configuration + translations"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.models import Widget
from app.services.cache_service import cache_get, cache_set

router = APIRouter(prefix="/widget-api", tags=["Widget Public"])


@router.get("/config/{widget_key}")
async def get_widget_config(widget_key: str, db: AsyncSession = Depends(get_db)):
    """Public endpoint: returns widget configuration for embed."""
    # Try cache first
    cached = await cache_get(f"widget_config:{widget_key}")
    if cached:
        return cached

    result = await db.execute(
        select(Widget).where(Widget.widget_key == widget_key, Widget.is_active == True)
    )
    widget = result.scalar_one_or_none()
    if not widget:
        raise HTTPException(status_code=404, detail="Widget non trouvé")

    config = {
        "id": widget.id,
        "widget_key": widget.widget_key,
        "name": widget.name,
        "settings": {
            "greeting": widget.settings.get("greeting", "Bonjour ! Comment puis-je vous aider ?"),
            "color": widget.settings.get("color", "#2563eb"),
            "position": widget.settings.get("position", "bottom-right"),
            "logo": widget.settings.get("logo", None),
            "agent_name": widget.settings.get("agent_name", "Support"),
            "online_message": widget.settings.get("online_message", "Nous sommes là pour vous aider."),
            "offline_message": widget.settings.get("offline_message", "Laissez-nous un message."),
            "languages": widget.settings.get("languages", ["fr"]),
        },
    }

    # Cache for 10 minutes
    await cache_set(f"widget_config:{widget_key}", config, ttl=600)
    return config
