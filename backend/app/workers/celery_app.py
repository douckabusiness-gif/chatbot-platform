"""Celery worker tasks"""
import os
from celery import Celery
from celery.utils.log import get_task_logger
from app.core.config import get_settings
from app.services.doc_processor import process_document
from app.services.rag_service import index_chunks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

settings = get_settings()
logger = get_task_logger(__name__)

celery_app = Celery(
    "chatbot_platform",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)

# Separate sync engine for Celery (sync operations where needed)
from sqlalchemy import create_engine as _sync_engine

sync_engine = _sync_engine(
    settings.DATABASE_URL.replace("+asyncpg", "+psycopg2")
    .replace("postgresql+asyncpg", "postgresql+psycopg2")
)


@celery_app.task(name="process_uploaded_document")
def process_uploaded_document(doc_id: str, file_path: str, filename: str, org_id: str, language: str):
    """Process an uploaded document: parse, chunk, embed, index."""
    from app.models.models import Document
    from sqlalchemy.orm import Session

    logger.info(f"Processing document {doc_id}: {filename}")

    try:
        # Parse and chunk
        import asyncio
        chunks, count = asyncio.run(process_document(file_path, filename))

        if not chunks:
            raise ValueError("No text extracted from document")

        # Index in Qdrant
        indexed_count = asyncio.run(index_chunks(org_id, doc_id, chunks, language))

        # Update document status
        with Session(sync_engine) as session:
            doc = session.get(Document, doc_id)
            if doc:
                doc.chunk_count = indexed_count
                doc.status = "ready"
                session.commit()

        logger.info(f"Document {doc_id} processed: {indexed_count} chunks indexed")

    except Exception as e:
        logger.error(f"Error processing document {doc_id}: {e}")
        with Session(sync_engine) as session:
            doc = session.get(Document, doc_id)
            if doc:
                doc.status = "error"
                session.commit()
        raise
