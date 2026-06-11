"""FAQ endpoint: serves KB documents as FAQ pairs"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.core.database import get_db
from app.models.models import Widget, Document, KnowledgeBase
from app.services.rag_service import qdrant
from qdrant_client.models import ScrollRequest, Filter, FieldCondition, MatchValue

router = APIRouter(tags=["FAQ"])


@router.get("/chat/faq")
async def get_faq(widget_key: str, db: AsyncSession = Depends(get_db)):
    """Get FAQ items for a widget from its KB documents."""
    result = await db.execute(
        select(Widget).where(Widget.widget_key == widget_key, Widget.is_active == True)
    )
    widget = result.scalar_one_or_none()
    if not widget:
        return []

    # Get KB docs
    kb_result = await db.execute(
        select(KnowledgeBase).where(
            KnowledgeBase.org_id == widget.org_id,
        )
    )
    kbs = kb_result.scalars().all()

    faq_items = []
    for kb in kbs:
        # Get chunks from Qdrant
        try:
            collection = f"kb_{widget.org_id}_{kb.language or 'fr'}"
            scroll = qdrant.scroll(
                collection_name=collection,
                limit=50,
                with_payload=True,
            )
            for point in scroll[0]:
                text = point.payload.get("text", "")
                # Extract Q&A pattern from text
                if "?" in text[:100]:
                    parts = text.split("?", 1)
                    q = parts[0].strip() + "?"
                    a = parts[1].strip()[:300]
                    faq_items.append({"q": q, "a": a})
                elif len(faq_items) < 20:
                    # Use chunk as-is for non-QA content
                    faq_items.append({
                        "q": text[:80] + ("..." if len(text) > 80 else ""),
                        "a": text[:300],
                    })
        except Exception:
            pass

    return faq_items[:30]
