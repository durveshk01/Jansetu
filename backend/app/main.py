import logging
import uuid
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from time import monotonic

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm.exc import StaleDataError

from .database import engine, init_db
from .routers import (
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
from .settings import settings

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    if settings().demo_enabled:
        from .seed import seed

        seed()
    yield
    engine.dispose()


app = FastAPI(title="JanSetu API", version="1.1.0", lifespan=lifespan)

for module in (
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

# Fixed windows per connected peer. One process per small instance.
windows: OrderedDict[tuple[str, str], tuple[float, int]] = OrderedDict()


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = uuid.uuid4().hex
    path = request.url.path
    upload = path.endswith(("/attachments", "/analyze-image"))
    login = path in {"/api/auth/login", "/api/auth/register"}
    write = request.method in {"POST", "PATCH"}
    limited = write and (upload or login or settings().demo_enabled)
    denied = False
    if limited:
        key = (
            request.client.host if request.client else "local",
            "upload" if upload else "auth" if login else "write",
        )
        start, count = windows.pop(key, (monotonic(), 0))
        if monotonic() - start >= 60:
            start, count = monotonic(), 0
        denied = count >= (8 if upload else 30 if login else 60)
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
    if request.headers.get("authorization") or login:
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
            connection.execute(text("SELECT 1"))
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
        "anchoring": bool(config() and os.getenv("BLOCKCHAIN_PRIVATE_KEY")),
    }


app.add_middleware(
    CORSMiddleware,
    allow_origins=[s.strip() for s in settings().cors_origins.split(",") if s.strip()],
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Request-ID"],
)
