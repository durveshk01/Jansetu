import hashlib
import io

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..models import Complaint, User
from ..schemas import QuestionIn, TranslationIn, TriageIn
from ..security import current_user, get_db
from ..services.ai import answer, classify, detect_duplicates, priority
from ..services.workflow import TERMINAL, scoped

router = APIRouter()


@router.post("/api/ai/classify-complaint")
def ai_classify(data: TriageIn, user: User = Depends(current_user)):
    c = classify(data.description, data.category)
    p = priority(data.description, c["category"], data.affected_people)
    return {**c, **p, "classification_reason": c["reason"]}


@router.post("/api/ai/detect-duplicates")
def ai_duplicates(
    data: TriageIn, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    items = db.scalars(
        scoped(user)
        .where(Complaint.status.not_in(TERMINAL))
        .order_by(Complaint.created_at.desc(), Complaint.id)
        .limit(250)
    ).all()
    return {
        "possible_duplicates": detect_duplicates(
            data.description,
            data.category,
            data.latitude,
            data.longitude,
            items,
        )
    }


@router.post("/api/ai/assistant")
def assistant(data: QuestionIn):
    return answer(data.query, data.language)


@router.post("/api/ai/translate")
def translate(data: TranslationIn):
    return {
        "text": data.text,
        "language": data.target_language,
        "translated": False,
        "notice": "Translation service is not configured; original text returned.",
    }


@router.post("/api/ai/analyze-image")
async def image_analysis(
    file: UploadFile = File(...), user: User = Depends(current_user)
):
    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(415, "Upload a JPEG, PNG, or WebP image")
    from ..settings import settings

    config = settings()
    max_bytes = min(config.upload_limit_mb, 10) * 1024**2
    raw = await file.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise HTTPException(413, "Image exceeds the configured size limit")
    from PIL import Image, ImageFilter, UnidentifiedImageError

    from ..services.evidence import IMAGES

    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format != IMAGES[file.content_type]:
                raise HTTPException(
                    415, "Image contents do not match the declared type"
                )
            w, h = image.size
            if w * h > 12_000_000:
                raise HTTPException(413, "Image dimensions exceed the limit")
            image.thumbnail((512, 512))
            gray = image.convert("L")
            hist = gray.histogram()
            dark_fraction = sum(hist[:65]) / sum(hist)
            edges = gray.filter(ImageFilter.FIND_EDGES).histogram()
            edge_density = sum(edges[100:]) / sum(edges)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Unreadable image") from exc
    return {
        "filename": file.filename,
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "image_features": {
            "width": w,
            "height": h,
            "dark_pixel_fraction": round(dark_fraction, 3),
            "edge_density": round(edge_density, 3),
        },
        "suggestion": "Human review recommended.",
        "model": "Pillow grayscale histogram and edge filter",
    }
