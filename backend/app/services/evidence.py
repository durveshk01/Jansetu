"""Private evidence validation and storage. The storage key is always server-owned."""

import hashlib
import io
import re
import unicodedata
import wave
from pathlib import Path

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Attachment, Complaint
from ..settings import settings

IMAGES = {"image/jpeg": "JPEG", "image/png": "PNG", "image/webp": "WEBP"}
EXTENSIONS = {
    "image/jpeg": (".jpg", ".jpeg"),
    "image/png": (".png",),
    "image/webp": (".webp",),
    "application/pdf": (".pdf",),
    "audio/webm": (".webm",),
    "audio/wav": (".wav",),
}


def checked_name(filename: str, mime: str, raw: bytes) -> str:
    if mime not in EXTENSIONS:
        raise HTTPException(415, "Unsupported attachment type")
    basename = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(
        c
        for c in unicodedata.normalize("NFC", basename)
        if not unicodedata.category(c).startswith("C")
    ).strip()
    if not name or len(name) > 240 or not name.lower().endswith(EXTENSIONS[mime]):
        raise HTTPException(
            422, "The filename must have an extension matching the file type"
        )
    valid = False
    if mime in IMAGES:
        try:
            with Image.open(io.BytesIO(raw)) as picture:
                if picture.width * picture.height > 12_000_000:
                    raise HTTPException(413, "Image dimensions exceed the limit")
                if picture.format == IMAGES[mime]:
                    picture.verify()
                    with Image.open(io.BytesIO(raw)) as decoded:
                        decoded.load()
                    valid = True
        except (
            UnidentifiedImageError,
            Image.DecompressionBombError,
            ValueError,
            SyntaxError,
            OSError,
        ):
            pass
    elif mime == "application/pdf":
        from pypdf import PdfReader
        from pypdf.errors import PyPdfError

        if re.match(rb"%PDF-[12]\.\d\b", raw) and raw.rstrip().endswith(b"%%EOF"):
            try:
                reader = PdfReader(io.BytesIO(raw), strict=True)
                valid = "/Root" in reader.trailer and (
                    reader.is_encrypted or reader.root_object.get("/Type") == "/Catalog"
                )
            except (PyPdfError, ValueError, KeyError, OSError, RecursionError):
                pass
    elif mime == "audio/wav":
        try:
            with wave.open(io.BytesIO(raw)) as recording:
                frames = recording.getnframes()
                size = frames * recording.getsampwidth() * recording.getnchannels()
                valid = (
                    0 < size <= len(raw) and len(recording.readframes(frames)) == size
                )
        except (EOFError, wave.Error):
            pass
    elif mime == "audio/webm":
        valid = (
            raw.startswith(b"\x1a\x45\xdf\xa3")
            and b"\x42\x82\x84webm" in raw[:256]
            and any(codec in raw[:65536] for codec in (b"A_OPUS", b"A_VORBIS"))
        )
    if not valid:
        raise HTTPException(415, "File contents do not match the declared type")
    return name


def private_path(attachment: Attachment) -> Path:
    root = Path(settings().upload_dir).resolve()
    expected = root / attachment.id
    stored = Path(attachment.path)
    if expected.parent != root or stored.is_symlink() or stored.resolve() != expected:
        raise HTTPException(404, "Attachment unavailable")
    return expected


def read_evidence(attachment: Attachment) -> bytes:
    if attachment.path:
        try:
            raw = private_path(attachment).read_bytes()
        except FileNotFoundError as exc:
            raise HTTPException(404, "Attachment unavailable") from exc
    elif attachment.content is not None:
        raw = attachment.content
    else:
        raise HTTPException(404, "Attachment unavailable")
    if attachment.sha256 and hashlib.sha256(raw).hexdigest() != attachment.sha256:
        raise HTTPException(409, "Evidence integrity verification failed")
    return raw


def baseline_legacy_evidence(db: Session) -> tuple[int, list[str]]:
    """Record what exists today. Keep missing objects and previous digests intact."""
    from .workflow import record_event

    completed = 0
    missing = []
    cursor = ""
    pending = select(Attachment.id, Attachment.complaint_id).where(
        Attachment.sha256.is_(None), Attachment.deleted_at.is_(None)
    )
    while rows := db.execute(
        pending.where(Attachment.id > cursor).order_by(Attachment.id).limit(100)
    ).all():
        for attachment_id, complaint_id in rows:
            cursor = attachment_id
            case = db.scalars(
                select(Complaint).where(Complaint.id == complaint_id).with_for_update()
            ).one()
            item = db.get(Attachment, attachment_id, populate_existing=True)
            if item is None or item.deleted_at or item.sha256:
                db.rollback()
                continue
            try:
                checksum = hashlib.sha256(read_evidence(item)).hexdigest()
            except (HTTPException, OSError):
                db.rollback()
                missing.append(attachment_id)
                continue
            item.sha256 = checksum
            record_event(
                db,
                case,
                None,
                "EVIDENCE_BASELINED",
                "Existing evidence inventoried.",
                public=False,
                reference=f"{attachment_id}:{checksum}",
            )
            db.commit()
            completed += 1
    return completed, missing
