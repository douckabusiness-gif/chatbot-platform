"""Push Notification API — Web Push for PWA"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.models import User
from app.services.auth_deps import get_current_user

router = APIRouter(prefix="/push", tags=["Push"])

# In-memory push subscription store (use DB in production)
_push_subscriptions: dict[str, list[dict]] = {}


@router.post("/subscribe")
async def subscribe_push(
    body: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Store a push notification subscription."""
    org_id = current_user.org_id
    if org_id not in _push_subscriptions:
        _push_subscriptions[org_id] = []

    # Avoid duplicates
    endpoint = body.get("endpoint", "")
    _push_subscriptions[org_id] = [
        s for s in _push_subscriptions[org_id] if s.get("endpoint") != endpoint
    ]
    _push_subscriptions[org_id].append(body)

    return {"status": "subscribed", "org_id": org_id}


@router.post("/unsubscribe")
async def unsubscribe_push(
    body: dict,
    current_user: User = Depends(get_current_user),
):
    """Remove a push subscription."""
    org_id = current_user.org_id
    endpoint = body.get("endpoint", "")
    if org_id in _push_subscriptions:
        _push_subscriptions[org_id] = [
            s for s in _push_subscriptions[org_id] if s.get("endpoint") != endpoint
        ]
    return {"status": "unsubscribed"}


@router.post("/send")
async def send_push_notification(
    body: dict,
    current_user: User = Depends(get_current_user),
):
    """Send a push notification to all subscribed agents in the org.
    
    Requires pywebpush: pip install pywebpush
    """
    org_id = current_user.org_id
    subs = _push_subscriptions.get(org_id, [])

    if not subs:
        return {"sent": 0, "message": "Aucun abonné"}

    title = body.get("title", "Chatbot Platform")
    message = body.get("message", "Nouvelle notification")
    url = body.get("url", "/admin/")

    sent = 0
    try:
        from pywebpush import webpush, WebPushException

        for sub in subs:
            try:
                webpush(
                    subscription_info=sub,
                    data=json.dumps({"title": title, "body": message, "url": url}),
                    vapid_private_key=body.get("vapid_private_key", ""),
                    vapid_claims={"sub": f"mailto:admin@{org_id}.local"},
                )
                sent += 1
            except WebPushException:
                pass
            except Exception:
                pass
    except ImportError:
        return {"sent": 0, "message": "pywebpush non installé. pip install pywebpush"}

    return {"sent": sent, "total": len(subs)}


import json
