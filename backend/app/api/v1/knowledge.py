"""Knowledge Base management + document upload"""
import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.core.database import get_db
from app.core.config import get_settings
from app.models.models import Organization, KnowledgeBase, Document, User
from app.schemas.schemas import KBCreate, KBOut
from app.services.auth_deps import get_current_user, require_role
from app.workers.celery_app import process_uploaded_document

settings = get_settings()
router = APIRouter(prefix="/kb", tags=["Knowledge Base"])


@router.post("", response_model=KBOut, status_code=201)
async def create_kb(
    body: KBCreate,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_role("super_admin", "org_admin")),
):
    kb = KnowledgeBase(**body.model_dump())
    db.add(kb)
    await db.commit()
    await db.refresh(kb)
    return kb


@router.get("", response_model=list[KBOut])
async def list_kb(
    org_id: str | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    stmt = select(
        KnowledgeBase,
        func.count(Document.id).label("doc_count"),
    ).outerjoin(Document, Document.kb_id == KnowledgeBase.id).group_by(KnowledgeBase.id)

    if org_id:
        stmt = stmt.where(KnowledgeBase.org_id == org_id)
    elif current_user.org_id:
        stmt = stmt.where(KnowledgeBase.org_id == current_user.org_id)

    result = await db.execute(stmt)
    rows = result.all()
    return [
        KBOut(
            id=row[0].id,
            name=row[0].name,
            org_id=row[0].org_id,
            language=row[0].language,
            document_count=row[1],
            created_at=row[0].created_at,
        )
        for row in rows
    ]


@router.post("/{kb_id}/documents")
async def upload_document(
    kb_id: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("super_admin", "org_admin", "department_head")),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Fichier requis")

    # Validate KB exists and user has access
    result = await db.execute(select(KnowledgeBase).where(KnowledgeBase.id == kb_id))
    kb = result.scalar_one_or_none()
    if not kb:
        raise HTTPException(status_code=404, detail="Base de connaissances non trouvée")

    # Check file size
    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(status_code=400, detail=f"Fichier trop volumineux (max {settings.MAX_UPLOAD_SIZE_MB}MB)")

    # Save to disk
    upload_dir = os.path.join(settings.UPLOAD_DIR, kb.org_id, kb_id)
    os.makedirs(upload_dir, exist_ok=True)
    file_path = os.path.join(upload_dir, f"{file.filename}")
    with open(file_path, "wb") as f:
        f.write(content)

    # Create DB record
    doc = Document(
        kb_id=kb_id,
        filename=file.filename,
        file_type=os.path.splitext(file.filename)[1],
        file_size=len(content),
        status="pending",
    )
    db.add(doc)
    await db.commit()
    await db.refresh(doc)

    # Enqueue processing
    process_uploaded_document.delay(
        doc_id=doc.id,
        file_path=file_path,
        filename=file.filename,
        org_id=kb.org_id,
        language=kb.language or "fr",
    )

    return {"id": doc.id, "status": "pending", "message": "Document en cours de traitement"}


@router.get("/{kb_id}/documents")
async def list_documents(kb_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Document).where(Document.kb_id == kb_id).order_by(Document.uploaded_at.desc())
    )
    docs = result.scalars().all()
    return [
        {
            "id": d.id,
            "filename": d.filename,
            "file_type": d.file_type,
            "file_size": d.file_size,
            "chunk_count": d.chunk_count,
            "status": d.status,
            "uploaded_at": d.uploaded_at.isoformat(),
        }
        for d in docs
    ]
