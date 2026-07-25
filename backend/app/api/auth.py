from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, create_refresh_token, decode_token, verify_password
from app.db import get_db
from app.deps import get_current_user, org_is_active
from app.models import User, UserStatus
from app.schemas import AccessTokenResponse, LoginRequest, RefreshRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

# One uniform 401 for every login failure: never reveal whether the email exists.
_login_error = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise _login_error
    if user.status != UserStatus.active:
        raise _login_error
    if not org_is_active(db, user.org_id):
        raise _login_error

    user.last_login = datetime.now(timezone.utc)
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=create_access_token(user.id, user.org_id, user.role.value),
        refresh_token=create_refresh_token(user.id, user.org_id, user.role.value),
        user=UserOut.model_validate(user),
    )


@router.post("/refresh", response_model=AccessTokenResponse)
def refresh(body: RefreshRequest, db: Session = Depends(get_db)) -> AccessTokenResponse:
    invalid = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token")
    try:
        payload = decode_token(body.refresh_token)
    except jwt.PyJWTError:
        raise invalid
    if payload.get("type") != "refresh":
        raise invalid
    user = db.get(User, int(payload["sub"]))
    if user is None or user.status != UserStatus.active:
        raise invalid
    # Without this, a user in a suspended org could renew access tokens forever.
    if not org_is_active(db, user.org_id):
        raise invalid
    return AccessTokenResponse(access_token=create_access_token(user.id, user.org_id, user.role.value))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(_: User = Depends(get_current_user)) -> Response:
    # JWTs are stateless; the client discards its tokens. Endpoint exists to
    # complete the API contract (and for audit logging in Phase 2).
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
