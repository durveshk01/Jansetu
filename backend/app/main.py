import logging
import uuid
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import monotonic

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from .database import SessionLocal, engine, init_db
from .models import Complaint, User
from .routers import (
    account_actions,
    admin,
    ai,
    audit,
    auth,
    complaints,
    gis,
    notifications,
    reports,
    services,
)
from .services.limits import shared_limit
from .settings import settings

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    if settings().env == "production":
        with SessionLocal() as db:
            if db.scalar(
                select(User.id).where(User.email.like("%@jansetu.demo")).limit(1)
            ) or db.scalar(
                select(Complaint.id)
                .where(Complaint.tracking_id.like("JS-DEMO%"))
                .limit(1)
            ):
                raise RuntimeError(
                    "Production requires a database free of demonstration accounts and records"
                )
    if settings().demo_enabled:
        from .seed import seed

        seed()
    yield
    engine.dispose()


app = FastAPI(title="JanSetu API", version="1.1.0", lifespan=lifespan)

for module in (
    account_actions,
    auth,
    complaints,
    admin,
    ai,
    gis,
    notifications,
    reports,
    audit,
    services,
):
    app.include_router(module.router)


class UploadLimit:
    """Cap the entire multipart stream before the parser can spool an oversized file."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or not scope["path"].endswith(("/attachments", "/analyze-image"))
        ):
            return await self.app(scope, receive, send)
        cfg = settings()
        mb = cfg.upload_limit_mb
        ceiling = mb * 1024**2 + 65536
        headers = dict(scope["headers"])
        length = headers.get(b"content-length", b"")
        if length.isdigit() and int(length) > ceiling:
            return await JSONResponse({"detail": "Attachment exceeds size limit"}, 413)(
                scope, receive, send
            )
        seen = 0

        async def limited_receive():
            nonlocal seen
            part = await receive()
            seen += len(part.get("body", b""))
            if seen > ceiling:
                raise StarletteHTTPException(413, "Attachment exceeds size limit")
            return part

        return await self.app(scope, limited_receive, send)


app.add_middleware(UploadLimit)


@app.exception_handler(RequestValidationError)
async def invalid_fields(_: Request, exc: RequestValidationError):
    return JSONResponse(
        {
            "detail": [
                {"loc": e["loc"], "msg": e["msg"], "type": e["type"]}
                for e in exc.errors()
            ]
        },
        422,
    )


# Fixed windows per connected peer. One process per small instance.
windows: OrderedDict[tuple[str, str], tuple[float, int]] = OrderedDict()


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = uuid.uuid4().hex
    path = request.url.path
    upload = path.endswith(("/attachments", "/analyze-image"))
    login = path.startswith("/api/auth/")
    write = request.method in {"POST", "PATCH", "DELETE"}
    limited = write and path != "/api/admin/escalations"
    denied = False
    if limited:
        key = (
            request.client.host if request.client else "local",
            "upload" if upload else "auth" if login else "write",
        )
        maximum = 8 if upload else 30 if login else 60
        if settings().env == "production":
            try:
                denied = await run_in_threadpool(shared_limit, *key, maximum)
            except SQLAlchemyError:
                return JSONResponse(
                    {"detail": "Request limit service unavailable"}, 503
                )
        else:
            start, count = windows.pop(key, (monotonic(), 0))
            if monotonic() - start >= 60:
                start, count = monotonic(), 0
            denied = count >= maximum
            windows[key] = start, count + 1
            if len(windows) > 8192:
                windows.popitem(last=False)
    response = (
        JSONResponse(
            {"detail": "Too many requests. Try again in a minute."},
            429,
            headers={"Retry-After": "60"},
        )
        if denied
        else await call_next(request)
    )
    response.headers.update(
        {
            "X-Request-ID": rid,
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
        }
    )
    if settings().env == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.headers.get("authorization") or login or path == "/api/config":
        response.headers["Cache-Control"] = "no-store"
    log.info(
        "request_id=%s method=%s status=%s", rid, request.method, response.status_code
    )
    return response


@app.exception_handler(StaleDataError)
async def conflict(_: Request, __: StaleDataError) -> JSONResponse:
    return JSONResponse({"detail": "The complaint changed. Refresh and retry."}, 409)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "jansetu-api"}


@app.get("/ready")
def ready() -> JSONResponse:
    try:
        with engine.connect() as connection:
            revision = connection.scalar(
                text("SELECT version_num FROM alembic_version")
            )
            if revision != "4e063ba9c857":
                return JSONResponse({"status": "migration_required"}, 503)
    except SQLAlchemyError:
        return JSONResponse({"status": "unavailable"}, 503)
    return JSONResponse({"status": "ready"})


@app.get("/api/config")
def portal_config() -> dict:
    if settings().demo_enabled:
        from .seed import DEMO_PASSWORD

        return {
            "demo": True,
            "email": "citizen@jansetu.demo",
            "password": DEMO_PASSWORD,
        }
    import os

    from .services.anchoring import config

    return {
        "demo": False,
        "environment": settings().env,
        "release": os.getenv("VERCEL_GIT_COMMIT_SHA") or os.getenv("JANSETU_RELEASE_SHA"),
        "email_enabled": settings().email_enabled,
        "anchoring": bool(config() and os.getenv("BLOCKCHAIN_PRIVATE_KEY")),
    }


app.add_middleware(
    CORSMiddleware,
    allow_origins=[s.strip() for s in settings().cors_origins.split(",") if s.strip()],
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Request-ID"],
)
