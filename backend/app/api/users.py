from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db import get_db
from app.deps import get_current_org_id, require_roles
from app.models import Role, User, UserStatus
from app.schemas import UserCreate, UserOut, UserUpdate
from app.services.audit import write_audit_log

router = APIRouter(prefix="/users", tags=["users"])

require_org_admin = require_roles(Role.org_admin)

# org_admin may "assign roles up to editor" — never org_admin or super_admin.
_ASSIGNABLE_ROLES = {Role.editor.value, Role.viewer.value}


def _get_user_in_own_org(db: Session, user_id: int, org_id: int) -> User:
    user = db.get(User, user_id)
    # 404, not 403, when the user belongs to a different org: never confirm
    # that a given id exists outside the caller's own organization.
    if user is None or user.org_id != org_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="user not found")
    return user


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_org_admin),
    org_id: int = Depends(get_current_org_id),
) -> User:
    if body.role not in _ASSIGNABLE_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="org_admin may only assign editor or viewer")
    if db.scalar(select(User).where(User.email == body.email.lower())) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="email already in use")

    user = User(
        org_id=org_id,
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        full_name=body.full_name,
        role=Role(body.role),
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
        detail={"email": user.email, "role": user.role.value},
    )
    db.commit()
    db.refresh(user)
    return user


@router.get("", response_model=list[UserOut])
def list_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_org_admin),
    org_id: int = Depends(get_current_org_id),
) -> list[User]:
    return list(db.scalars(select(User).where(User.org_id == org_id).order_by(User.id)))


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    body: UserUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_org_admin),
    org_id: int = Depends(get_current_org_id),
) -> User:
    target = _get_user_in_own_org(db, user_id, org_id)

    changing_role_or_status = body.role is not None or body.status is not None
    if target.id == actor.id and changing_role_or_status:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="cannot change your own role or status")

    changes: dict = {}
    if body.full_name is not None:
        target.full_name = body.full_name
        changes["full_name"] = body.full_name
    if body.role is not None:
        if body.role not in _ASSIGNABLE_ROLES:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="org_admin may only assign editor or viewer")
        target.role = Role(body.role)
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
            detail=changes,
        )
    db.commit()
    db.refresh(target)
    return target


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_org_admin),
    org_id: int = Depends(get_current_org_id),
) -> None:
    target = _get_user_in_own_org(db, user_id, org_id)
    if target.id == actor.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="cannot deactivate your own account")

    # Soft delete only: the frontend spec calls this "deactivate", and a hard
    # delete would break FK references from documents/messages/feedback.
    target.status = UserStatus.disabled
    write_audit_log(
        db,
        org_id=org_id,
        actor_user_id=actor.id,
        action="user.deactivate",
        target_type="user",
        target_id=target.id,
    )
    db.commit()
