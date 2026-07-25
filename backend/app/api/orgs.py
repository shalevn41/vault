from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db import get_db
from app.deps import require_roles
from app.models import (
    AuditLog,
    Conversation,
    Document,
    Feedback,
    Organization,
    OrgStatus,
    Role,
    User,
    UserStatus,
)
from app.schemas import (
    OrgCreate,
    OrgOut,
    OrgUpdate,
    OrgWithAdminOut,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.services.audit import write_audit_log

router = APIRouter(prefix="/orgs", tags=["orgs"])

require_super_admin = require_roles(Role.super_admin)

# super_admin is global by definition (org_id IS NULL) — it can never be
# assigned to a user that belongs to an organization.
_ORG_SCOPED_ROLES = {Role.org_admin.value, Role.editor.value, Role.viewer.value}


@router.post("", response_model=OrgWithAdminOut, status_code=status.HTTP_201_CREATED)
def create_org(
    body: OrgCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_super_admin),
) -> OrgWithAdminOut:
    if db.scalar(select(Organization).where(Organization.slug == body.slug)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="slug already in use")
    if db.scalar(select(User).where(User.email == body.admin_email.lower())) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="admin_email already in use")

    org = Organization(name=body.name, slug=body.slug, status=OrgStatus.active)
    db.add(org)
    db.flush()  # assigns org.id before we reference it below

    admin_user = User(
        org_id=org.id,
        email=body.admin_email.lower(),
        password_hash=hash_password(body.admin_password),
        full_name=body.admin_full_name,
        role=Role.org_admin,
    )
    db.add(admin_user)
    db.flush()  # assigns admin_user.id for the audit log target_id

    write_audit_log(
        db,
        org_id=org.id,
        actor_user_id=actor.id,
        action="org.create",
        target_type="organization",
        target_id=org.id,
        detail={"name": org.name, "slug": org.slug, "admin_email": admin_user.email},
    )
    db.commit()
    db.refresh(org)
    db.refresh(admin_user)
    return OrgWithAdminOut(org=OrgOut.model_validate(org), admin_user=UserOut.model_validate(admin_user))


@router.get("", response_model=list[OrgOut])
def list_orgs(db: Session = Depends(get_db), _: User = Depends(require_super_admin)) -> list[Organization]:
    return list(db.scalars(select(Organization).order_by(Organization.id)))


@router.patch("/{org_id}", response_model=OrgOut)
def update_org(
    org_id: int,
    body: OrgUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_super_admin),
) -> Organization:
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="organization not found")

    changes: dict = {}
    if body.name is not None:
        org.name = body.name
        changes["name"] = body.name
    if body.status is not None:
        try:
            org.status = OrgStatus(body.status)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="invalid status")
        changes["status"] = body.status

    if changes:
        write_audit_log(
            db,
            org_id=org.id,
            actor_user_id=actor.id,
            action="org.update",
            target_type="organization",
            target_id=org.id,
            detail=changes,
        )
    db.commit()
    db.refresh(org)
    return org


# --- super_admin user management, scoped to any organization -----------------
# An org_admin cannot act on another org_admin (see api/users.py); these are the
# endpoints where a super_admin can, for any org.


def _get_org_or_404(db: Session, org_id: int) -> Organization:
    org = db.get(Organization, org_id)
    if org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="organization not found")
    return org


def _get_user_in_org(db: Session, org_id: int, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or user.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")
    return user


def _user_has_history(db: Session, user_id: int) -> bool:
    """True if any record references this user. Hard-deleting such a user would
    either break a FK or erase the audit trail that CLAUDE.md requires."""
    referencing = (
        select(Document.id).where(Document.uploaded_by == user_id),
        select(Conversation.id).where(Conversation.user_id == user_id),
        select(Feedback.id).where(Feedback.user_id == user_id),
        select(AuditLog.id).where(AuditLog.actor_user_id == user_id),
    )
    return any(db.scalar(stmt.limit(1)) is not None for stmt in referencing)


def _validate_assignable_role(role: str) -> Role:
    if role not in _ORG_SCOPED_ROLES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="role must be one of: org_admin, editor, viewer",
        )
    return Role(role)


@router.post("/{org_id}/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_org_user(
    org_id: int,
    body: UserCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_super_admin),
) -> User:
    _get_org_or_404(db, org_id)
    role = _validate_assignable_role(body.role)
    if db.scalar(select(User).where(User.email == body.email.lower())) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="email already in use")

    user = User(
        org_id=org_id,
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        full_name=body.full_name,
        role=role,
    )
    db.add(user)
    db.flush()

    write_audit_log(
        db,
        org_id=org_id,
        actor_user_id=actor.id,
        action="user.create",
        target_type="user",
        target_id=user.id,
        detail={"email": user.email, "role": user.role.value, "by": "super_admin"},
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("/{org_id}/users", response_model=list[UserOut])
def list_org_users(
    org_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_super_admin),
) -> list[User]:
    _get_org_or_404(db, org_id)
    return list(db.scalars(select(User).where(User.org_id == org_id).order_by(User.id)))


@router.patch("/{org_id}/users/{user_id}", response_model=UserOut)
def update_org_user(
    org_id: int,
    user_id: int,
    body: UserUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_super_admin),
) -> User:
    _get_org_or_404(db, org_id)
    target = _get_user_in_org(db, org_id, user_id)

    changes: dict = {}
    if body.full_name is not None:
        target.full_name = body.full_name
        changes["full_name"] = body.full_name
    if body.role is not None:
        target.role = _validate_assignable_role(body.role)
        changes["role"] = body.role
    if body.status is not None:
        try:
            target.status = UserStatus(body.status)
        except ValueError:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="invalid status")
        changes["status"] = body.status

    if changes:
        write_audit_log(
            db,
            org_id=org_id,
            actor_user_id=actor.id,
            action="user.update",
            target_type="user",
            target_id=target.id,
            detail={**changes, "by": "super_admin"},
        )
    db.commit()
    db.refresh(target)
    return target


@router.delete("/{org_id}/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_org_user(
    org_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_super_admin),
) -> None:
    _get_org_or_404(db, org_id)
    target = _get_user_in_org(db, org_id, user_id)

    if _user_has_history(db, target.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="user has activity history and cannot be deleted — deactivate instead (PATCH status=disabled)",
        )

    write_audit_log(
        db,
        org_id=org_id,
        actor_user_id=actor.id,
        action="user.delete",
        target_type="user",
        target_id=target.id,
        detail={"email": target.email, "role": target.role.value},
    )
    db.delete(target)
    db.commit()
