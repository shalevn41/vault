import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_org_id, get_current_user
from app.models import Conversation, Message, MessageRole, User
from app.schemas import ChatRequest, ChatResponse, ConversationDetailOut, ConversationOut
from app.services.embeddings import embed_texts
from app.services.llm import generate_answer
from app.services.vectorstore import search_chunks

router = APIRouter(tags=["chat"])

TOP_K = 6
LOW_CONFIDENCE_THRESHOLD = 0.35
NOT_FOUND_ANSWER = "לא מצאתי תשובה לכך בנהלים"


def _get_conversation_in_own_scope(db: Session, conversation_id: int, org_id: int, user_id: int) -> Conversation:
    conversation = db.get(Conversation, conversation_id)
    if conversation is None or conversation.org_id != org_id or conversation.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="conversation not found")
    return conversation


@router.post("/chat", response_model=ChatResponse)
def chat(
    body: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    org_id: int = Depends(get_current_org_id),
) -> ChatResponse:
    if body.conversation_id is not None:
        conversation = _get_conversation_in_own_scope(db, body.conversation_id, org_id, user.id)
    else:
        conversation = Conversation(org_id=org_id, user_id=user.id)
        db.add(conversation)
        db.flush()

    db.add(Message(conversation_id=conversation.id, role=MessageRole.user, content=body.question))

    start = time.perf_counter()

    query_vector = embed_texts([body.question])[0]
    results = search_chunks(org_id, query_vector, top_k=TOP_K)
    top_score = results[0].score if results else 0.0

    if top_score < LOW_CONFIDENCE_THRESHOLD:
        answer = NOT_FOUND_ANSWER
        sources: list[str] = []
    else:
        chunks = [r.payload for r in results]
        answer = generate_answer(body.question, chunks)
        sources = list(dict.fromkeys(c["document_title"] for c in chunks))

    latency_ms = int((time.perf_counter() - start) * 1000)

    assistant_message = Message(
        conversation_id=conversation.id,
        role=MessageRole.assistant,
        content=answer,
        retrieved_chunk_ids=[str(r.id) for r in results],
        confidence=top_score,
        latency_ms=latency_ms,
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)

    return ChatResponse(
        conversation_id=conversation.id,
        message_id=assistant_message.id,
        answer=answer,
        sources=sources,
        confidence=top_score,
    )


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    org_id: int = Depends(get_current_org_id),
) -> list[Conversation]:
    return list(
        db.scalars(
            select(Conversation)
            .where(Conversation.org_id == org_id, Conversation.user_id == user.id)
            .order_by(Conversation.started_at.desc())
        )
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    org_id: int = Depends(get_current_org_id),
) -> Conversation:
    conversation = _get_conversation_in_own_scope(db, conversation_id, org_id, user.id)
    conversation.messages = list(
        db.scalars(select(Message).where(Message.conversation_id == conversation.id).order_by(Message.created_at))
    )
    return conversation
