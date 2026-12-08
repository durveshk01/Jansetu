from datetime import UTC, datetime, timedelta
from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import select

from app.cli import create_admin
from app.database import SessionLocal
from app.main import app, windows
from app.models import AuditRecord, Complaint, Feedback, Notification, User
from app.services.escalation import escalate
from app.settings import Settings, normalize_database_url, settings


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as http:
        yield http


@pytest.fixture(scope="module")
def auth(client):
    windows.clear()
    cache = {}

    def headers(name):
        if name not in cache:
            response = client.post(
                "/api/auth/login",
                json={"email": name + "@jansetu.demo", "password": "JanSetuDemo!2026"},
            )
            assert response.status_code == 200, response.text
            cache[name] = {"Authorization": "Bearer " + response.json()["access_token"]}
        return cache[name]

    return headers


def new_case(client, auth):
    response = client.post(
        "/api/complaints",
        headers=auth("citizen"),
        json={
            "title": "Road surface test",
            "description": "Tarmac broke near the stop",
            "category": "Roads and potholes",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_driver(scheme):
    assert (
        normalize_database_url(scheme + "://name:p%25%3A@host/db?sslmode=require")
        == "postgresql+psycopg://name:p%25%3A@host/db?sslmode=require"
    )


def test_production_settings(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(env="production")
    with pytest.raises(ValueError, match="Demo data"):
        Settings(env="production", secret_key="x" * 40, demo_mode=True)
    assert normalize_database_url("sqlite:///demo.db") == "sqlite:///demo.db"


def test_bootstrap_idempotent():
    with SessionLocal() as db:
        email = f"admin-{uuid4().hex}@example.org"
        assert create_admin(db, email, "test-only-password-first")
        digest = db.scalar(select(User.password_hash).where(User.email == email))
        assert not create_admin(db, email, "test-only-password-second")
        assert (
            db.scalar(select(User.password_hash).where(User.email == email)) == digest
        )


def test_role_boundaries_and_feedback(client, auth):
    case = new_case(client, auth)
    path = "/api/complaints/" + case["id"]
    assert client.get(path, headers=auth("citizen2")).status_code == 404
    assert client.get(path, headers=auth("manager2")).status_code == 404
    assert client.get(path, headers=auth("officer")).status_code == 200
    assert client.get(path, headers=auth("manager")).status_code == 200
    for name in ("admin", "superadmin"):
        assert client.get(path, headers=auth(name)).status_code == 200
    assert (
        client.post(
            path + "/feedback", headers=auth("citizen"), json={"rating": 5}
        ).status_code
        == 409
    )
    assert (
        client.post(
            path + "/update-status",
            headers=auth("citizen"),
            json={"status": "RESOLVED"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            path + "/update-status",
            headers=auth("officer"),
            json={"status": "RESOLVED"},
        ).status_code
        == 409
    )
    assign = "/api/admin/complaints/" + case["id"] + "/assign"
    assert (
        client.post(
            assign,
            headers=auth("manager2"),
            json={"department_id": case["department_id"]},
        ).status_code
        == 404
    )
    with SessionLocal() as db:
        other = db.scalar(select(User).where(User.email == "manager2@jansetu.demo"))
        assert (
            client.post(
                assign,
                headers=auth("manager"),
                json={"department_id": other.department_id},
            ).status_code
            == 403
        )
    assert (
        client.post(
            assign,
            headers=auth("manager"),
            json={"department_id": case["department_id"]},
        ).status_code
        == 200
    )
    for target in ["IN PROGRESS", "RESOLVED"]:
        assert (
            client.post(
                path + "/update-status",
                headers=auth("officer"),
                json={
                    "status": target,
                    "note": "Repaired the damaged road surface."
                    if target == "RESOLVED"
                    else "",
                },
            ).status_code
            == 200
        )
    assert (
        client.post(
            path + "/feedback",
            headers=auth("citizen"),
            json={"rating": 4, "comment": "Repair complete"},
        ).status_code
        == 200
    )
    with SessionLocal() as db:
        saved = db.get(Feedback, case["id"])
        assert (saved.rating, saved.comment) == (4, "Repair complete")
    assert (
        client.post(path + "/reopen", headers=auth("citizen2"), json={}).status_code
        == 404
    )
    assert (
        client.post(
            path + "/reopen",
            headers=auth("citizen"),
            json={"reason": "Damage returned"},
        ).json()["status"]
        == "REOPENED"
    )


def test_escalation_once_and_broken_link(client, auth):
    case = new_case(client, auth)
    frozen = datetime(2020, 6, 1, tzinfo=UTC)
    with SessionLocal() as db:
        row = db.get(Complaint, case["id"])
        row.deadline = frozen - timedelta(hours=1)
        db.commit()
        assert escalate(db, frozen) == 1
        assert escalate(db, frozen) == 0
        assert db.scalar(
            select(Notification).where(
                Notification.message.contains(case["tracking_id"]),
                Notification.title == "Sla Escalated",
            )
        )
    verify = "/api/audit/" + case["id"] + "/verify"
    assert client.get(verify, headers=auth("citizen")).json()["checked"] == 2
    assert client.get(verify, headers=auth("citizen")).json()["valid"]
    with SessionLocal() as db:
        audit = db.scalar(
            select(AuditRecord).where(
                AuditRecord.complaint_id == case["id"], AuditRecord.sequence == 2
            )
        )
        audit.payload = "{}"
        db.commit()
        assert (
            client.get(verify, headers=auth("citizen")).json()["first_broken"]
            == audit.id
        )
    assert (
        client.post("/api/admin/escalations", headers=auth("citizen")).status_code
        == 403
    )


@pytest.mark.parametrize("storage", ["filesystem", "database"])
def test_private_files_and_comments(client, auth, monkeypatch, storage):
    monkeypatch.setattr(settings(), "attachment_storage", storage)
    case = new_case(client, auth)
    endpoint = "/api/complaints/" + case["id"] + "/attachments"
    image = BytesIO()
    Image.new("RGB", (16, 16), "white").save(image, "PNG")
    attachment = client.post(
        endpoint,
        headers=auth("citizen"),
        files={"file": ("map.png", image.getvalue(), "image/png")},
    )
    assert attachment.status_code == 200
    monkeypatch.setattr(
        settings(),
        "attachment_storage",
        "filesystem" if storage == "database" else "database",
    )
    link = endpoint + "/" + attachment.json()["id"]
    assert client.get(link, headers=auth("citizen2")).status_code == 404
    assert client.get(link, headers=auth("manager2")).status_code == 404
    assert client.get(link, headers=auth("citizen")).content == image.getvalue()
    internal = "/api/admin/complaints/" + case["id"] + "/comments"
    assert (
        client.post(
            internal, headers=auth("manager"), json={"text": "internal note"}
        ).status_code
        == 200
    )
    assert client.get(internal, headers=auth("citizen")).status_code == 403
    assert client.get(internal, headers=auth("manager2")).status_code == 404
    assert (
        "internal note"
        not in client.get("/api/complaints/" + case["id"], headers=auth("citizen")).text
    )


def test_merge_and_aggregates(client, auth):
    first, second = new_case(client, auth), new_case(client, auth)
    merge = "/api/admin/complaints/" + first["id"] + "/merge"
    assert (
        client.post(
            merge, headers=auth("officer"), json={"target_id": second["id"]}
        ).status_code
        == 403
    )
    assert (
        client.post(
            merge, headers=auth("admin"), json={"target_id": second["tracking_id"]}
        ).json()["status"]
        == "MERGED"
    )
    assert (
        client.post(
            merge, headers=auth("admin"), json={"target_id": second["id"]}
        ).status_code
        == 409
    )
    data = client.get("/api/transparency").json()
    assert data["total"] >= 2 and first["tracking_id"] not in str(data)
    assert client.get("/ready").status_code == 200
    assert "x-request-id" in client.get("/health").headers


@pytest.mark.parametrize(
    "actor,staff,manager",
    [
        ("citizen", False, False),
        ("officer", True, False),
        ("manager", True, True),
        ("admin", True, True),
        ("superadmin", True, True),
    ],
)
def test_role_endpoint_matrix(client, auth, actor, staff, manager):
    headers = auth(actor)
    for path in ("/api/admin/dashboard", "/api/admin/analytics"):
        assert client.get(path, headers=headers).status_code == (200 if staff else 403)
    for path in ("/api/reports/complaints", "/api/reports/export"):
        assert client.get(path, headers=headers).status_code == (
            200 if manager else 403
        )
    assert client.get("/api/citizens/dashboard", headers=headers).status_code == (
        403 if staff else 200
    )
    assert client.get("/api/complaints?limit=0", headers=headers).status_code == 422


def test_private_lists_and_notifications(client, auth):
    case = new_case(client, auth)
    for name in ("manager2", "citizen2"):
        assert not client.get(
            "/api/complaints",
            headers=auth(name),
            params={"search": case["tracking_id"]},
        ).json()["items"]
    notification = client.get(
        "/api/notifications?limit=1", headers=auth("citizen")
    ).json()[0]
    path = "/api/notifications/" + notification["id"] + "/read"
    assert client.patch(path, headers=auth("citizen2")).status_code == 404
    assert client.patch(path, headers=auth("citizen")).json() == {"read": True}
    timeline = client.get(
        "/api/complaints/" + case["id"] + "?timeline_limit=1", headers=auth("citizen")
    ).json()
    assert len(timeline["timeline"]) == 1


def test_auth_rate_limit_and_headers(client):
    windows.clear()
    try:
        for _ in range(30):
            assert client.post("/api/auth/login", json={}).status_code == 422
        response = client.post(
            "/api/auth/login", json={}, headers={"Origin": "http://localhost:3000"}
        )
        assert response.status_code == 429 and response.headers["retry-after"] == "60"
        assert response.headers["x-content-type-options"] == "nosniff"
        assert (
            response.headers["access-control-allow-origin"] == "http://localhost:3000"
        )
    finally:
        windows.clear()
