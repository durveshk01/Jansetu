from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..models import AnchorSubmission, AuditRecord, User
from ..security import current_user, get_db, roles
from ..services import anchoring
from ..services.workflow import get_case, verify_chain
from ..settings import settings

router = APIRouter()


@router.get("/api/blockchain/records/{cid}")
def records(
    cid: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    case = get_case(db, user, cid)
    rows = db.scalars(
        select(AuditRecord)
        .where(AuditRecord.complaint_id == case.id)
        .order_by(AuditRecord.created_at, AuditRecord.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        {
            "id": r.id,
            "event_type": r.event_type,
            "prev_hash": r.prev_hash,
            "event_hash": r.event_hash,
            "tx_hash": r.tx_hash,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/api/audit/{cid}/verify")
def verify(cid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return verify_chain(db, get_case(db, user, cid).id)


@router.get("/api/blockchain/verify/{rid}")
def verify_record(
    rid: str, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    row = db.get(AuditRecord, rid)
    if row is None:
        raise HTTPException(404, "Record not found")
    get_case(db, user, row.complaint_id)
    try:
        on_chain = anchoring.confirmed(row, db.get(AnchorSubmission, rid))
    except Exception as exc:
        raise HTTPException(503, "Could not read the chain receipt") from exc
    return {
        "record_id": rid,
        "event_hash": row.event_hash,
        "tx_hash": row.tx_hash,
        "verification": "VERIFIED ON-CHAIN" if on_chain else "NOT VERIFIED",
        "chain": verify_chain(db, row.complaint_id),
    }


@router.post("/api/blockchain/anchor/{rid}")
def anchor(
    rid: str,
    user: User = Depends(roles("super_administrator", "government_administrator")),
    db: Session = Depends(get_db),
):
    if settings().demo_enabled:
        raise HTTPException(403, "Public demo accounts cannot sign chain transactions")
    row = db.scalar(select(AuditRecord).where(AuditRecord.id == rid).with_for_update())
    if not row:
        raise HTTPException(404, "Record not found")
    get_case(db, user, row.complaint_id)
    if not verify_chain(db, row.complaint_id)["valid"]:
        raise HTTPException(409, "A complete local chain is required")
    submission = db.get(AnchorSubmission, rid)
    try:
        if not submission:
            if row.tx_hash:
                raise HTTPException(
                    409, "This record already has an external transaction"
                )
            submission = anchoring.sign_anchor(row, db)
            db.add(submission)
            db.commit()
        if row.tx_hash is None:
            raise HTTPException(409, "Missing transaction hash")
        anchoring.broadcast(submission, row.tx_hash)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "Concurrent submission. Retry this record.") from exc
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            503, "Chain submission unavailable. Retry this record."
        ) from exc
    return verify_record(rid, user, db)
