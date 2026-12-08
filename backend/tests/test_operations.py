from datetime import UTC, date, datetime, timedelta
from hashlib import sha256
from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import SecretStr
from sqlalchemy import select

from app.database import SessionLocal
from app.main import app
from app.models import Attachment, Complaint, Notification, User
from app.services import ai, delivery
from app.services.analytics import aggregate
from app.services.escalation import escalate
from app.services.sla import case_deadline, utc
from app.services.workflow import transition
from app.settings import settings


@pytest.fixture(scope="module")
def http():
    with TestClient(app) as client:
        yield client


def signup(http):
    data = {
        "name": "Acceptance Citizen",
        "email": f"{uuid4().hex}@example.org",
        "password": "private-test-password",
    }
    response = http.post("/api/auth/register", json=data)
    response.raise_for_status()
    return data, {"Authorization": "Bearer " + response.json()["access_token"]}


def staff(http, name="manager"):
    response = http.post(
        "/api/auth/login",
        json={"email": name + "@jansetu.demo", "password": "JanSetuDemo!2026"},
    )
    response.raise_for_status()
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def filing(**options):
    return {
        "title": "Damaged road surface",
        "description": "The road surface needs repair.",
        "category": "Roads and potholes",
        **options,
    }


def test_receipt_replay_and_separate_reports(http):
    _, owner = signup(http)
    payload = filing(
        submission_key=str(uuid4()),
        latitude=18.51,
        longitude=73.85,
        district="Pune",
        locality="Camp",
    )

    def submit(data):
        return http.post("/api/complaints", json=data, headers=owner)

    case = submit(payload).json()
    assert submit(payload).json()["id"] == case["id"]
    assert submit({**payload, "title": "A different road"}).status_code == 409
    assert (
        submit({**payload, "submission_key": str(uuid4())}).json()["id"] != case["id"]
    )
    assert submit(filing(latitude=18.51)).status_code == 422
    assert submit(filing(description=" " * 12)).status_code == 422
    assert submit(filing(category="unknown")).status_code == 422
    assert (
        len(
            http.get(
                "/api/complaints?district=Pune&locality=Camp", headers=owner
            ).json()["items"]
        )
        == 2
    )
    nearby = http.get(
        "/api/gis/nearby?latitude=18.51&longitude=73.85", headers=owner
    ).json()
    assert len(nearby) == 2 and nearby[0]["distance_km"] == 0


def test_revocation_and_profile_validation(http):
    identity, first = signup(http)
    login = http.post(
        "/api/auth/login",
        json={"email": identity["email"], "password": identity["password"]},
    ).json()
    second = {"Authorization": "Bearer " + login["access_token"]}
    assert first != second
    patch = "/api/citizens/profile"
    assert http.patch(patch, headers=first, json={"phone": "X" * 31}).status_code == 422
    assert (
        http.patch(
            patch, headers=first, json={"role": "department_manager"}
        ).status_code
        == 422
    )
    assert (
        http.patch(patch, headers=first, json={"language": "mr", "city": "पुणे"}).json()[
            "city"
        ]
        == "पुणे"
    )
    for _ in range(2):
        assert http.post("/api/auth/logout", headers=first).status_code == 200
    assert http.get(patch, headers=first).status_code == 401
    assert http.get(patch, headers=second).json()["language"] == "mr"


def test_authenticated_password_change_replaces_sessions(http):
    data, old = signup(http)
    current = data["password"]
    replacement = uuid4().hex
    changed = (
        http.post(
            "/api/auth/change-password",
            headers=old,
            json={"current_password": current, "new_password": replacement},
        )
        .raise_for_status()
        .json()
    )
    assert http.get("/api/auth/me", headers=old).status_code == 401
    assert (
        http.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer " + changed["access_token"]},
        ).status_code
        == 200
    )
    assert (
        http.post("/api/auth/login", json={**data, "password": replacement}).status_code
        == 200
    )
    assert http.post("/api/auth/login", json=data).status_code == 401


def test_information_request_and_classification_review(http):
    _, owner = signup(http)
    manager = staff(http)
    case = http.post("/api/complaints", headers=owner, json=filing()).json()
    path = "/api/complaints/" + case["id"]

    def status(target, note=""):
        return http.post(
            path + "/update-status",
            headers=manager,
            json={"status": target, "note": note},
        )

    assert status("REJECTED").status_code == 422
    assert status("RECEIVED").json()["status"] == "RECEIVED"
    assert status("UNDER REVIEW").status_code == 200
    paused = status("AWAITING INFORMATION", "Which crossing?").json()
    assert paused["sla_paused"] and not paused["overdue"]
    resumed = http.post(
        path + "/updates", headers=owner, json={"reason": "The east crossing."}
    ).json()
    assert resumed["status"] == "UNDER REVIEW" and not resumed["sla_paused"]
    assert resumed["timeline"][-1]["previous_status"] == "AWAITING INFORMATION"
    assert any(
        n["title"] == "Citizen replied" and case["tracking_id"] in n["message"]
        for n in http.get("/api/notifications", headers=manager).json()
    )
    override = "/api/admin/complaints/" + case["id"] + "/classification"
    correction = {
        "category": "Traffic",
        "priority": "High",
        "reason": "Signal maintenance review",
    }
    assert http.post(override, headers=owner, json=correction).status_code == 403
    reviewed = http.post(override, headers=manager, json=correction).json()
    assert reviewed["recommendation"] == case["recommendation"]
    assert (
        reviewed["category"] == "Traffic"
        and reviewed["deadline"] == resumed["deadline"]
    )
    assert http.get("/api/audit/" + case["id"] + "/verify", headers=owner).json()[
        "valid"
    ]


def test_reopened_case_uses_reviewed_priority_and_notifies_assignee(http):
    _, citizen = signup(http)
    case = http.post("/api/complaints", headers=citizen, json=filing()).json()
    officer = staff(http, "officer")
    officer_id = http.get("/api/auth/me", headers=officer).json()["id"]
    path = "/api/complaints/" + case["id"]
    admin_path = "/api/admin/complaints/" + case["id"]
    http.post(
        admin_path + "/assign", headers=officer, json={"officer_id": officer_id}
    ).raise_for_status()
    http.post(
        admin_path + "/classification",
        headers=staff(http),
        json={
            "category": case["category"],
            "priority": "Critical",
            "reason": "Inspected by supervisor",
        },
    ).raise_for_status()
    for target in ("IN PROGRESS", "RESOLVED"):
        http.post(
            path + "/update-status",
            headers=officer,
            json={"status": target, "note": "Repair checked"},
        ).raise_for_status()
    result = http.post(
        path + "/reopen", headers=citizen, json={"reason": "Issue returned"}
    )
    result.raise_for_status()
    reopened = result.json()
    opened_at = datetime.fromisoformat(reopened["timeline"][-1]["created_at"])
    due_at = datetime.fromisoformat(reopened["deadline"])
    assert abs((due_at - opened_at) - timedelta(hours=4)) < timedelta(seconds=2)
    assert any(
        n["title"] == "Reopened" and case["tracking_id"] in n["message"]
        for n in http.get("/api/notifications", headers=officer).json()
    )


def test_paused_and_delayed_escalation(http, monkeypatch):
    _, owner = signup(http)
    case = http.post("/api/complaints", headers=owner, json=filing()).json()
    start = datetime(2025, 1, 25, 17, 30, tzinfo=UTC)  # 23:00 IST
    monkeypatch.setattr(settings(), "sla_holidays", {date(2025, 1, 26)})
    monkeypatch.setattr(settings(), "sla_category_hours", {"Roads and potholes": 3})
    deadline = case_deadline(start, "Roads and potholes", "Road Maintenance", 72)
    assert deadline == start + timedelta(hours=27)
    with SessionLocal() as db:
        row = db.get(Complaint, case["id"])
        row.status, row.deadline = "IN PROGRESS", deadline
        transition(row, "AWAITING INFORMATION", start + timedelta(minutes=30))
        db.commit()
        resume = start + timedelta(days=4)
        assert escalate(db, resume, cid=row.id) == 0
        transition(row, "IN PROGRESS", resume)
        db.commit()
        assert utc(row.deadline) == resume + timedelta(hours=2, minutes=30)
        assert escalate(db, resume + timedelta(days=10), cid=row.id) == 1
        assert escalate(db, resume + timedelta(days=11), cid=row.id) == 0
    history = http.get("/api/admin/escalations", headers=staff(http)).json()
    assert any(r["id"] == case["id"] for r in history)
    assert all(
        r["id"] != case["id"]
        for r in http.get(
            "/api/admin/escalations", headers=staff(http, "manager2")
        ).json()
    )


@pytest.mark.parametrize("storage", ["database", "filesystem"])
def test_evidence_integrity_withdrawal_and_retry(http, monkeypatch, storage):
    monkeypatch.setattr(settings(), "attachment_storage", storage)
    _, owner = signup(http)
    case = http.post("/api/complaints", headers=owner, json=filing()).json()
    path = "/api/complaints/" + case["id"] + "/attachments"
    blob = BytesIO()
    Image.new("RGB", (3, 4), "blue").save(blob, "PNG")
    content = blob.getvalue()

    def upload(name, raw, mime):
        return http.post(path, headers=owner, files={"file": (name, raw, mime)})

    assert upload("note.png", b"ordinary text", "image/png").status_code == 415
    assert upload("note.pdf", content, "application/pdf").status_code == 415
    assert upload("note.png", b"x" * (2 * 1024**2 + 1), "image/png").status_code == 413
    added = upload("evidence.png", content, "image/png").json()
    assert added["sha256"] == sha256(content).hexdigest()
    assert upload("evidence.png", content, "image/png").json()["id"] == added["id"]
    url = path + "/" + added["id"]
    assert http.delete(url, headers=staff(http)).status_code == 403
    assert http.get(url, headers=owner).content == content
    with SessionLocal() as db:
        item = db.get(Attachment, added["id"])
        item.sha256 = "0" * 64
        db.commit()
    assert http.get(url, headers=owner).status_code == 409
    assert http.delete(url, headers=owner).status_code == 204
    assert http.delete(url, headers=owner).status_code == 204
    assert http.get(url, headers=owner).status_code == 404
    assert http.get(path, headers=owner).json() == []


def test_document_upload_and_legacy_baseline(http, monkeypatch):
    from pypdf import PdfWriter

    from app.services.evidence import baseline_legacy_evidence

    monkeypatch.setattr(settings(), "attachment_storage", "database")
    _, owner = signup(http)
    case = http.post("/api/complaints", headers=owner, json=filing()).json()
    path = "/api/complaints/" + case["id"] + "/attachments"
    document = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(document)
    raw = document.getvalue()
    upload = http.post(
        path, headers=owner, files={"file": ("report.pdf", raw, "application/pdf")}
    )
    upload.raise_for_status()
    with SessionLocal() as db:
        item = db.get(Attachment, upload.json()["id"])
        item.sha256 = None
        db.commit()
        completed, missing = baseline_legacy_evidence(db)
        assert completed >= 1 and item.id not in missing
        assert db.get(Attachment, item.id).sha256 == sha256(raw).hexdigest()
        assert baseline_legacy_evidence(db)[0] == 0
    assert http.get(path + "/" + item.id, headers=owner).content == raw


def test_public_cells_require_distinct_people(http):
    _, owner = signup(http)
    for _ in range(5):
        http.post(
            "/api/complaints",
            headers=owner,
            json=filing(latitude=10.01, longitude=79.01),
        ).raise_for_status()
    report = http.get("/api/transparency").json()
    assert not any(x["cell"] == "10.0, 79.0" for x in report["hotspots"])
    with SessionLocal() as db:
        cases = select(Complaint).where(Complaint.latitude == 10.01)
        assert aggregate(db, cases)["hotspots"][0]["count"] == 5
        assert aggregate(db, cases, public=True)["categories"] == {}


def test_multilingual_fallback_and_manual_review(monkeypatch):
    def unavailable():
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(ai, "load_model", unavailable)
    for phrase in ("पानी पाइप में रिसाव", "पाणी गळती", "water pipe leaking"):
        rec = ai.classify(phrase)
        assert rec["category"] == "Water supply" and rec["source"] == "keyword"
        assert rec["confidence"] is None and rec["summary"] == phrase
    assert ai.classify("Please look into this")["source"] == "manual_review"
    assert ai.classify("traffic", "Drainage")["source"] == "citizen"
    assert ai.priority("आग", "Other civic problems")["urgent"]


def test_verified_email_reset_and_outbox(http, monkeypatch):
    identity, owner = signup(http)
    config = settings()
    for key, value in {
        "demo_mode": False,
        "seed_demo_data": False,
        "resend_api_key": SecretStr("fixture"),
        "notification_from": "test@example.org",
    }.items():
        monkeypatch.setattr(config, key, value)
    messages = []

    def accept(address, subject, text, key):
        messages.append((subject, text, key))
        return "provider-receipt"

    monkeypatch.setattr(delivery, "provider_email", accept)
    http.patch(
        "/api/citizens/profile", headers=owner, json={"email_updates": True}
    ).raise_for_status()
    http.post("/api/auth/request-verification", headers=owner).raise_for_status()

    def confirm(purpose, **extra):
        token = messages[-1][1].split("&token=")[1].split()[0]
        return http.post(
            "/api/auth/confirm-action",
            json={"purpose": purpose, "token": token, **extra},
        )

    assert confirm("verify").status_code == 200
    assert confirm("verify").status_code == 422
    http.post("/api/complaints", headers=owner, json=filing()).raise_for_status()
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == identity["email"]))
        note = db.scalars(
            select(Notification).where(Notification.user_id == user.id)
        ).one()
        assert note.email_status == "queued"
        now = datetime.now(UTC)

        def offline(*args):
            raise OSError("offline")

        monkeypatch.setattr(delivery, "provider_email", offline)
        assert delivery.deliver(db, now) == {"queued": 1}
        assert delivery.deliver(db, now) == {}
        monkeypatch.setattr(delivery, "provider_email", accept)
        assert delivery.deliver(db, now + timedelta(minutes=5)) == {"accepted": 1}
        assert delivery.deliver(db, now + timedelta(hours=1)) == {}
        db.refresh(note)
        assert note.email_provider_id == "provider-receipt" and note.email_attempts == 2
    http.post(
        "/api/auth/request-reset", json={"email": identity["email"]}
    ).raise_for_status()
    assert confirm("reset", password="changed-private-password").status_code == 200
    assert http.get("/api/auth/me", headers=owner).status_code == 401
    assert (
        http.post(
            "/api/auth/login",
            json={"email": identity["email"], "password": "changed-private-password"},
        ).status_code
        == 200
    )
