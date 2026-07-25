import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_token
from app.db import get_db
from app.models import Organization, OrgStatus, Role, User, UserStatus

bearer_scheme = HTTPBearer(auto_error=False)

_credentials_error = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if creds is None:
        raise _credentials_error
    try:
        payload = decode_token(creds.credentials)
    except jwt.PyJWTError:
        raise _credentials_error
    if payload.get("type") != "access":
        raise _credentials_error
    user = db.get(User, int(payload["sub"]))
    if user is None or user.status != UserStatus.active:
        raise _credentials_error
    return user


def require_roles(*roles: Role):
    def checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not enough permissions")
        return user

    return checker


def get_current_org_id(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> int:
    """The single seam every org-scoped query must go through — org_id always
    comes from the caller's JWT-derived user, never from a client-supplied
    body/query param.

    Also re-checks that the organization is still active on every request:
    login alone is not enough, because an access token issued before a
    suspension would otherwise keep working until it expires.
    """
    if user.org_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This action requires an organization-scoped account")
    if not org_is_active(db, user.org_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="organization is suspended")
    return user.org_id


def org_is_active(db: Session, org_id: int | None) -> bool:
    """A user with no org (the global super_admin) is never blocked by org status."""
    if org_id is None:
        return True
    org = db.get(Organization, org_id)
    return org is not None and org.status == OrgStatus.active
