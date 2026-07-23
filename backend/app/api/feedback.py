from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_org_id, get_current_user
from app.models import Conversation, Feedback, Message, MessageRole, Rating, User
from app.schemas import FeedbackOut, FeedbackRequest

router = APIRouter(tags=["feedback"])


def _get_own_assistant_message(db: Session, message_id: int, org_id: int, user_id: int) -> Message:
    message = db.get(Message, message_id)
    if message is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="message not found")
    conversation = db.get(Conversation, message.conversation_id)
    if conversation is None or conversation.org_id != org_id or conversation.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="message not found")
    if message.role != MessageRole.assistant:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="feedback only applies to assistant answers")
    return message


@router.post("/messages/{message_id}/feedback", response_model=FeedbackOut)
def submit_feedback(
    message_id: int,
    body: FeedbackRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    org_id: int = Depends(get_current_org_id),
) -> Feedback:
    message = _get_own_assistant_message(db, message_id, org_id, user.id)

    try:
        rating = Rating(body.rating)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="rating must be 'up' or 'down'")

    existing = db.scalar(
        select(Feedback).where(Feedback.message_id == message.id, Feedback.user_id == user.id)
    )
    if existing is not None:
        existing.rating = rating
        existing.comment = body.comment
        feedback = existing
    else:
        feedback = Feedback(message_id=message.id, user_id=user.id, rating=rating, comment=body.comment)
        db.add(feedback)

    db.commit()
    db.refresh(feedback)
    return feedback
