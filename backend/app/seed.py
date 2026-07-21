"""Idempotent seed of the global super_admin from SUPER_ADMIN_EMAIL / SUPER_ADMIN_PASSWORD.

Run from backend/:  python -m app.seed
"""

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db import SessionLocal
from app.models import Role, User, UserStatus


def seed_super_admin() -> None:
    if not settings.super_admin_email or not settings.super_admin_password:
        raise SystemExit("SUPER_ADMIN_EMAIL and SUPER_ADMIN_PASSWORD must be set in .env")

    email = settings.super_admin_email.lower()
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == email)) is not None:
            print(f"super_admin already exists: {email} — skipping")
            return
        db.add(
            User(
                org_id=None,
                email=email,
                password_hash=hash_password(settings.super_admin_password),
                full_name="Super Admin",
                role=Role.super_admin,
                status=UserStatus.active,
            )
        )
        db.commit()
        print(f"super_admin created: {email}")


if __name__ == "__main__":
    seed_super_admin()
