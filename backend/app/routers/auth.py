from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import User
from ..schemas import Login, Register
from ..security import current_user, get_db, hash_password, token_for, verify_password

router = APIRouter()


@router.post("/api/auth/register")
def register(data: Register, db: Session = Depends(get_db)):
    if len(data.password.encode()) > 72:
        raise HTTPException(422, "Password exceeds 72 bytes")
    if db.scalar(select(User).where(User.email == data.email.lower())):
        raise HTTPException(409, "Email is already registered")
    u = User(
        name=data.name,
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
        "user": {"id": u.id, "name": u.name, "email": u.email, "role": u.role},
    }


@router.post("/api/auth/login")
def login(data: Login, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == data.email.lower()))
    if not u or not verify_password(data.password, u.password_hash):
        raise HTTPException(401, "Incorrect email or password")
    return {
        "access_token": token_for(u),
        "token_type": "bearer",
        "user": {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "department_id": u.department_id,
        },
    }


@router.post("/api/auth/logout")
def logout(user: User = Depends(current_user)):
    return {"ok": True, "message": "Remove the bearer token from this browser."}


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
        "department_id": user.department_id,
    }


@router.get("/api/citizens/profile")
def profile(user: User = Depends(current_user)):
    return me(user)


@router.patch("/api/citizens/profile")
def update_profile(
    data: dict, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    for k in ("name", "phone", "city", "state", "language"):
        if k in data:
            setattr(user, k, str(data[k])[:120])
    db.commit()
    return me(user)
