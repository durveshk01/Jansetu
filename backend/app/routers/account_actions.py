from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..models import AccountAction, User
from ..security import current_user, get_db, hash_password
from ..services import delivery
from ..services.sla import utc
from ..settings import settings

router = APIRouter(prefix="/api/auth")


class ResetRequest(BaseModel):
    email: EmailStr


class Confirm(BaseModel):
    purpose: Literal["verify", "reset"]
    token: str = Field(min_length=32, max_length=128)
    password: str | None = Field(default=None, min_length=10, max_length=72)


def issue(db: Session, user: User, purpose: str) -> None:
    now = datetime.now(UTC)
    existing = db.scalar(
        select(AccountAction).where(
            AccountAction.user_id == user.id, AccountAction.purpose == purpose
        )
    )
    if existing:
        if now - utc(existing.created_at) < timedelta(minutes=2):
            return
        db.delete(existing)
        db.flush()
    secret = token_urlsafe(32)
    key = sha256(secret.encode()).hexdigest()
    db.add(
        AccountAction(
            digest=key,
            user_id=user.id,
            purpose=purpose,
            created_at=now,
            expires_at=now + timedelta(minutes=30),
        )
    )
    db.commit()
    origin = settings().cors_origins.split(",")[0].strip().rstrip("/")
    link = f"{origin}/account-action#purpose={purpose}&token={secret}"
    subject = (
        "Verify your JanSetu email"
        if purpose == "verify"
        else "Reset your JanSetu password"
    )
    delivery.provider_email(
        user.email,
        subject,
        f"{subject} using this link within 30 minutes.\n{link}\nIf you did not request this, you may ignore this email.",
        key,
    )


@router.post("/request-reset")
def request_reset(data: ResetRequest, db: Session = Depends(get_db)):
    if not settings().email_enabled:
        raise HTTPException(503, "Email recovery is unavailable")
    user = db.scalar(
        select(User).where(User.email == data.email.lower()).with_for_update()
    )
    if user and not user.disabled:
        try:
            issue(db, user, "reset")
        except (OSError, ValueError):
            # Use the same public response for every address.
            import logging

            logging.getLogger("uvicorn.error").warning(
                "password_reset_provider_unavailable"
            )
    return {"requested": True}


@router.post("/request-verification")
def request_verification(
    user: User = Depends(current_user), db: Session = Depends(get_db)
):
    if not settings().email_enabled:
        raise HTTPException(503, "Email verification is unavailable")
    account = db.scalars(select(User).where(User.id == user.id).with_for_update()).one()
    if not account.email_verified:
        try:
            issue(db, account, "verify")
        except (OSError, ValueError) as exc:
            raise HTTPException(503, "Email provider unavailable") from exc
    return {"requested": True}


@router.post("/confirm-action")
def confirm(data: Confirm, db: Session = Depends(get_db)):
    digest = sha256(data.token.encode()).hexdigest()
    action = db.scalar(
        select(AccountAction).where(
            AccountAction.digest == digest, AccountAction.purpose == data.purpose
        )
    )
    if not action or utc(action.expires_at) <= datetime.now(UTC):
        raise HTTPException(422, "The link is invalid or has expired")
    account = db.scalars(
        select(User).where(User.id == action.user_id).with_for_update()
    ).one()
    if data.purpose == "reset":
        if not data.password or len(data.password.encode()) > 72:
            raise HTTPException(
                422,
                "Choose a password of 10 characters or more and at most 72 UTF-8 bytes",
            )
        account.password_hash = hash_password(data.password)
        account.session_version += 1
    # Conditional consumption makes concurrent retries fail on both supported databases.
    consumed = db.execute(
        delete(AccountAction)
        .where(
            AccountAction.digest == digest, AccountAction.expires_at > datetime.now(UTC)
        )
        .returning(AccountAction.digest)
        .execution_options(synchronize_session=False)
    ).scalar_one_or_none()
    if consumed is None:
        raise HTTPException(422, "The link is invalid or has expired")
    account.email_verified = True
    db.commit()
    return {"confirmed": True}
