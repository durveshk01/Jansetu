from hashlib import sha256
from hmac import new as hmac_digest
from time import time

from sqlalchemy import case
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from ..database import SessionLocal
from ..models import RateWindow
from ..settings import settings


def count_request(db: Session, key: str, minute: int) -> int:
    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    stmt = insert(RateWindow).values(key=key, minute=minute, count=1)
    updated = stmt.on_conflict_do_update(
        index_elements=[RateWindow.key],
        set_={
            "minute": minute,
            "count": case((RateWindow.minute == minute, RateWindow.count + 1), else_=1),
        },
    ).returning(RateWindow.count)
    count = db.execute(updated).scalar_one()
    db.commit()
    return count


def shared_limit(peer: str, bucket: str, maximum: int) -> bool:
    key = hmac_digest(
        settings().secret_key.get_secret_value().encode(),
        f"{bucket}/{peer}".encode(),
        sha256,
    ).hexdigest()
    with SessionLocal() as db:
        return count_request(db, key, int(time() // 60)) > maximum
