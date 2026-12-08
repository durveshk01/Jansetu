from datetime import UTC, datetime
from hashlib import sha256

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import AccountAction, RevokedSession, User
from ..schemas import ChangePassword, Login, ProfileIn, Register
from ..security import (
    current_user,
    get_db,
    hash_password,
    oauth,
    token_claims,
    token_for,
    verify_password,
)
from ..settings import settings

router = APIRouter()


@router.post("/api/auth/register")
def register(data: Register, db: Session = Depends(get_db)):
    if (
        data.email.lower().endswith("@jansetu.demo")
        or len(data.name.strip()) < 2
        or len(data.email) > 255
    ):
        raise HTTPException(422, "Use a valid name and email address")
    if len(data.password.encode()) > 72:
        raise HTTPException(422, "Password exceeds 72 bytes")
    if db.scalar(select(User).where(User.email == data.email.lower())):
        raise HTTPException(409, "Email is already registered")
    u = User(
        name=data.name.strip(),
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        phone=data.phone,
        city=data.city,
        state=data.state,
        language=data.language,
        role="citizen",
    )
    db.add(u)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if db.scalar(select(User.id).where(User.email == data.email.lower())):
            raise HTTPException(409, "Email is already registered") from exc
        raise
    db.refresh(u)
    return {
        "access_token": token_for(u),
        "token_type": "bearer",
        "user": me(u),
    }


@router.post("/api/auth/login")
def login(data: Login, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == data.email.lower()))
    if (
        not u
        or u.disabled
        or (settings().env == "production" and u.email.endswith("@jansetu.demo"))
        or not verify_password(data.password, u.password_hash)
    ):
        raise HTTPException(401, "Incorrect email or password")
    return {
        "access_token": token_for(u),
        "token_type": "bearer",
        "user": me(u),
    }


@router.post("/api/auth/logout")
def logout(token: str = Depends(oauth), db: Session = Depends(get_db)):
    claims = token_claims(token)
    db.execute(
        delete(RevokedSession).where(RevokedSession.expires_at <= datetime.now(UTC))
    )
    key = sha256(token.encode()).hexdigest()
    if db.get(RevokedSession, key) is None:
        db.add(
            RevokedSession(
                digest=key, expires_at=datetime.fromtimestamp(claims["exp"], UTC)
            )
        )
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.get(RevokedSession, key) is None:
            raise
    return {"ok": True}


@router.post("/api/auth/change-password")
def change_password(
    data: ChangePassword,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if user.email.endswith("@jansetu.demo"):
        raise HTTPException(403, "Shared demonstration accounts have fixed credentials")
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(400, "The current password is incorrect")
    if len(data.new_password.encode()) > 72:
        raise HTTPException(422, "Password exceeds 72 bytes")
    # The previous digest is a compare-and-swap guard on both database engines.
    changed = db.scalar(
        update(User)
        .where(
            User.id == user.id,
            User.password_hash == user.password_hash,
            User.disabled.is_(False),
        )
        .values(
            password_hash=hash_password(data.new_password),
            session_version=User.session_version + 1,
        )
        .returning(User.id)
        .execution_options(synchronize_session=False)
    )
    if changed is None:
        raise HTTPException(409, "The account changed. Sign in again.")
    db.execute(
        delete(AccountAction).where(
            AccountAction.user_id == user.id, AccountAction.purpose == "reset"
        )
    )
    db.commit()
    db.refresh(user)
    return {"access_token": token_for(user), "token_type": "bearer", "user": me(user)}


@router.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return {
        "id": user.id,
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "city": user.city,
        "state": user.state,
        "language": user.language,
        "phone": user.phone,
        "email_updates": user.email_updates,
        "email_verified": user.email_verified,
        "email_enabled": settings().email_enabled,
        "department_id": user.department_id,
    }


@router.get("/api/citizens/profile")
def profile(user: User = Depends(current_user)):
    return me(user)


@router.patch("/api/citizens/profile")
def update_profile(
    data: ProfileIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(user, key, value)
    db.commit()
    return me(user)
