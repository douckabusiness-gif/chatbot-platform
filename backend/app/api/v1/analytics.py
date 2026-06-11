"""Analytics API routes"""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.models import User
from app.services.auth_deps import get_current_user
from app.services.analytics_service import get_org_analytics

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/dashboard")
async def analytics_dashboard(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get analytics for the current user's organization."""
    org_id = current_user.org_id
    if not org_id:
        return {"error": "Super admin: specify org_id parameter"}
    return await get_org_analytics(db, org_id, days)
