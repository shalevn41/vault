from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db import get_db
from app.deps import require_roles
from app.models import Organization, OrgStatus, Role, User
from app.schemas import OrgCreate, OrgOut, OrgUpdate, OrgWithAdminOut, UserOut
from app.services.audit import write_audit_log

router = APIRouter(prefix="/orgs", tags=["orgs"])

require_super_admin = require_roles(Role.super_admin)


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
