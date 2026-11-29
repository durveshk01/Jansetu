from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .database import SessionLocal
from .models import User
from .settings import settings

oauth = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(value: str) -> str:
    raw = value.encode()
    if len(raw) > 72:
        raise ValueError("Password exceeds the 72-byte bcrypt limit")
    return bcrypt.hashpw(raw, bcrypt.gensalt()).decode()


def verify_password(value: str, hashed: str) -> bool:
    return len(value.encode()) <= 72 and bcrypt.checkpw(value.encode(), hashed.encode())


def token_for(user: User) -> str:
    config = settings()
    expiry = datetime.now(UTC) + timedelta(minutes=config.jwt_expire_minutes)
    return jwt.encode(
        {"sub": user.id, "exp": expiry},
        config.secret_key.get_secret_value(),
        algorithm="HS256",
    )


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db


def current_user(token: str = Depends(oauth), db: Session = Depends(get_db)) -> User:
    try:
        uid = jwt.decode(
            token,
            settings().secret_key.get_secret_value(),
            algorithms=["HS256"],
            options={"require": ["sub", "exp"]},
        )["sub"]
    except jwt.InvalidTokenError as exc:
        raise HTTPException(401, "Invalid or expired access token") from exc
    user = db.get(User, uid)
    if user is None:
        raise HTTPException(401, "Account not found")
    return user


def roles(*allowed: str) -> Callable[..., User]:
    def guard(user: User = Depends(current_user)) -> User:
        if user.role not in allowed:
            raise HTTPException(403, "Insufficient role permissions")
        return user

    return guard
