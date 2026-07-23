from sqlalchemy.orm import Session

from app.models import AuditLog


def write_audit_log(
    db: Session,
    *,
    org_id: int | None,
    actor_user_id: int,
    action: str,
    target_type: str,
    target_id: int | None,
    detail: dict | None = None,
) -> None:
    """Adds the row to the session — caller commits as part of its own transaction."""
    db.add(
        AuditLog(
            org_id=org_id,
            actor_user_id=actor_user_id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            detail=detail,
        )
    )
