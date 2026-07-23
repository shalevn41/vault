import os

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_org_id, require_roles
from app.models import Document, DocumentStatus, Role, User
from app.schemas import DocumentOut
from app.services.audit import write_audit_log
from app.services.ingestion import run_ingestion
from app.services.parsing import ParsingError, parse_document
from app.services.vectorstore import delete_document_chunks

router = APIRouter(prefix="/documents", tags=["documents"])

require_editor = require_roles(Role.editor)

MAX_UPLOAD_BYTES = 20 * 1024 * 1024  # 20MB — not in the spec, a sane engineering default

_EXTENSION_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _resolve_mime_type(filename: str) -> str | None:
    ext = os.path.splitext(filename)[1].lower()
    return _EXTENSION_MIME_TYPES.get(ext)


def _get_document_in_own_org(db: Session, document_id: int, org_id: int) -> Document:
    document = db.get(Document, document_id)
    # 404, not 403, for a document in another org — same isolation pattern as /users.
    if document is None or document.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="document not found")
    return document


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
async def create_document(
    background_tasks: BackgroundTasks,
    file: UploadFile,
    title: str | None = Form(None),
    db: Session = Depends(get_db),
    actor: User = Depends(require_editor),
    org_id: int = Depends(get_current_org_id),
) -> Document:
    mime_type = _resolve_mime_type(file.filename or "")
    if mime_type is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="only .pdf and .docx files are supported")

    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="file exceeds 20MB limit")

    document = Document(
        org_id=org_id,
        title=title or os.path.splitext(file.filename or "document")[0],
        filename=file.filename or "document",
        mime_type=mime_type,
        size_bytes=len(data),
        status=DocumentStatus.processing,
        uploaded_by=actor.id,
        version=1,
    )
    db.add(document)
    db.flush()

    try:
        text = parse_document(data, mime_type)
    except ParsingError:
        document.status = DocumentStatus.failed
    else:
        background_tasks.add_task(run_ingestion, document.id, text)

    write_audit_log(
        db,
        org_id=org_id,
        actor_user_id=actor.id,
        action="document.create",
        target_type="document",
        target_id=document.id,
        detail={"title": document.title, "filename": document.filename, "status": document.status.value},
    )
    db.commit()
    db.refresh(document)
    return document


@router.get("", response_model=list[DocumentOut])
def list_documents(
    db: Session = Depends(get_db),
    _: User = Depends(require_editor),
    org_id: int = Depends(get_current_org_id),
) -> list[Document]:
    return list(db.scalars(select(Document).where(Document.org_id == org_id).order_by(Document.created_at.desc())))


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_editor),
    org_id: int = Depends(get_current_org_id),
) -> None:
    document = _get_document_in_own_org(db, document_id, org_id)
    delete_document_chunks(document.id)

    write_audit_log(
        db,
        org_id=org_id,
        actor_user_id=actor.id,
        action="document.delete",
        target_type="document",
        target_id=document.id,
        detail={"title": document.title, "filename": document.filename},
    )
    db.delete(document)
    db.commit()


@router.post("/{document_id}/replace", response_model=DocumentOut)
async def replace_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    file: UploadFile,
    title: str | None = Form(None),
    db: Session = Depends(get_db),
    actor: User = Depends(require_editor),
    org_id: int = Depends(get_current_org_id),
) -> Document:
    document = _get_document_in_own_org(db, document_id, org_id)

    mime_type = _resolve_mime_type(file.filename or "")
    if mime_type is None:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="only .pdf and .docx files are supported")

    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="file exceeds 20MB limit")

    delete_document_chunks(document.id)

    document.filename = file.filename or document.filename
    document.mime_type = mime_type
    document.size_bytes = len(data)
    document.version += 1
    if title:
        document.title = title

    try:
        text = parse_document(data, mime_type)
    except ParsingError:
        document.status = DocumentStatus.failed
    else:
        document.status = DocumentStatus.processing
        background_tasks.add_task(run_ingestion, document.id, text)

    write_audit_log(
        db,
        org_id=org_id,
        actor_user_id=actor.id,
        action="document.replace",
        target_type="document",
        target_id=document.id,
        detail={"title": document.title, "filename": document.filename, "version": document.version},
    )
    db.commit()
    db.refresh(document)
    return document
