import logging

from app.db import SessionLocal
from app.models import Document, DocumentStatus
from app.services.chunking import chunk_text
from app.services.embeddings import embed_texts
from app.services.vectorstore import delete_document_chunks, upsert_chunks

logger = logging.getLogger(__name__)


def run_ingestion(document_id: int, text: str) -> None:
    """Runs as a FastAPI BackgroundTask, after the HTTP response is already
    sent — needs its own DB session since the request-scoped one is closed."""
    db = SessionLocal()
    try:
        document = db.get(Document, document_id)
        if document is None:
            return
        try:
            chunks = chunk_text(text)
            vectors = embed_texts(chunks)
            # A replace re-runs ingestion for the same document_id: clear any
            # previous points first so a shrinking document doesn't leave stale chunks.
            delete_document_chunks(document_id)
            upsert_chunks(
                org_id=document.org_id,
                document_id=document.id,
                document_title=document.title,
                chunks=chunks,
                vectors=vectors,
            )
            document.status = DocumentStatus.ready
        except Exception:
            logger.exception("ingestion failed for document_id=%s", document_id)
            document.status = DocumentStatus.failed
        db.commit()
    finally:
        db.close()
