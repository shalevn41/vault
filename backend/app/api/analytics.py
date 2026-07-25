from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_org_id, require_roles
from app.models import Conversation, Message, MessageRole, Role, User
from app.schemas import AnalyticsSummary, FailedQuestion, TopQuestion, UsagePoint

router = APIRouter(prefix="/analytics", tags=["analytics"])

# Both roles are granted "view org analytics" in the spec's role table.
require_analytics_access = require_roles(Role.editor, Role.org_admin)

LOW_CONFIDENCE_THRESHOLD = 0.35
USAGE_DAYS = 14
SUMMARY_DAYS = 7


def _since(days: int) -> datetime:
    return datetime.now(timezone.utc) - timedelta(days=days)


def _org_messages(org_id: int):
    """messages has no org_id of its own — every analytics query must reach it
    through conversations, or it would leak across organizations."""
    return select(Message).join(Conversation, Conversation.id == Message.conversation_id).where(
        Conversation.org_id == org_id
    )


@router.get("/summary", response_model=AnalyticsSummary)
def summary(
    db: Session = Depends(get_db),
    _: User = Depends(require_analytics_access),
    org_id: int = Depends(get_current_org_id),
) -> AnalyticsSummary:
    since = _since(SUMMARY_DAYS)

    questions = db.scalar(
        select(func.count())
        .select_from(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Conversation.org_id == org_id, Message.role == MessageRole.user, Message.created_at >= since)
    )

    active_users = db.scalar(
        select(func.count(func.distinct(Conversation.user_id)))
        .select_from(Conversation)
        .where(Conversation.org_id == org_id, Conversation.started_at >= since)
    )

    answers = db.scalar(
        select(func.count())
        .select_from(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Conversation.org_id == org_id, Message.role == MessageRole.assistant, Message.created_at >= since)
    )
    failed = db.scalar(
        select(func.count())
        .select_from(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(
            Conversation.org_id == org_id,
            Message.role == MessageRole.assistant,
            Message.created_at >= since,
            Message.confidence < LOW_CONFIDENCE_THRESHOLD,
        )
    )

    return AnalyticsSummary(
        questions_this_week=questions or 0,
        active_users=active_users or 0,
        failed_percentage=round((failed or 0) / answers * 100, 1) if answers else 0.0,
    )


@router.get("/top-questions", response_model=list[TopQuestion])
def top_questions(
    db: Session = Depends(get_db),
    _: User = Depends(require_analytics_access),
    org_id: int = Depends(get_current_org_id),
    limit: int = 10,
) -> list[TopQuestion]:
    rows = db.execute(
        select(Message.content, func.count().label("count"))
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Conversation.org_id == org_id, Message.role == MessageRole.user)
        .group_by(Message.content)
        .order_by(func.count().desc(), Message.content)
        .limit(limit)
    ).all()
    return [TopQuestion(question=r.content, count=r.count) for r in rows]


@router.get("/failed-questions", response_model=list[FailedQuestion])
def failed_questions(
    db: Session = Depends(get_db),
    _: User = Depends(require_analytics_access),
    org_id: int = Depends(get_current_org_id),
    limit: int = 10,
) -> list[FailedQuestion]:
    # A question and its answer share an identical created_at (func.now() is
    # transaction time in PostgreSQL), so the question preceding a low-confidence
    # answer can only be found by id order, not by timestamp.
    paired = (
        select(
            Message.role.label("role"),
            Message.confidence.label("confidence"),
            func.lag(Message.content)
            .over(partition_by=Message.conversation_id, order_by=Message.id)
            .label("question"),
        )
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Conversation.org_id == org_id)
        .subquery()
    )

    rows = db.execute(
        select(
            paired.c.question,
            func.count().label("count"),
            func.avg(paired.c.confidence).label("avg_confidence"),
        )
        .where(
            paired.c.role == MessageRole.assistant,
            paired.c.confidence < LOW_CONFIDENCE_THRESHOLD,
            paired.c.question.is_not(None),
        )
        .group_by(paired.c.question)
        .order_by(func.count().desc(), paired.c.question)
        .limit(limit)
    ).all()

    return [
        FailedQuestion(question=r.question, count=r.count, avg_confidence=round(float(r.avg_confidence), 3))
        for r in rows
    ]


@router.get("/usage", response_model=list[UsagePoint])
def usage(
    db: Session = Depends(get_db),
    _: User = Depends(require_analytics_access),
    org_id: int = Depends(get_current_org_id),
) -> list[UsagePoint]:
    since = _since(USAGE_DAYS)
    day = func.date_trunc("day", Message.created_at).label("day")

    rows = db.execute(
        select(day, func.count().label("count"))
        .select_from(Message)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .where(Conversation.org_id == org_id, Message.role == MessageRole.user, Message.created_at >= since)
        .group_by(day)
        .order_by(day)
    ).all()

    counts = {r.day.date().isoformat(): r.count for r in rows}

    # Emit every day in the window, including zeros, so the chart has no gaps.
    today = datetime.now(timezone.utc).date()
    return [
        UsagePoint(date=(d := (today - timedelta(days=offset))).isoformat(), count=counts.get(d.isoformat(), 0))
        for offset in range(USAGE_DAYS - 1, -1, -1)
    ]
