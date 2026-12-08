import os
import secrets
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image


@contextmanager
def running_api():
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-access-log",
        ],
        cwd=Path(__file__).resolve().parents[1],
        env={
            key: os.environ[key]
            for key in (
                "PATH",
                "SYSTEMROOT",
                "WINDIR",
                "TEMP",
                "TMP",
                "TMPDIR",
                "LANG",
                "ENV",
                "DATABASE_URL",
                "SECRET_KEY",
                "ATTACHMENT_STORAGE",
                "DEMO_MODE",
                "SEED_DEMO_DATA",
            )
            if key in os.environ
        },
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=10
        ) as client:
            end = time.monotonic() + 40
            while time.monotonic() < end:
                assert process.poll() is None, (
                    "The disposable API exited during startup"
                )
                try:
                    if client.get("/ready").status_code == 200:
                        break
                except httpx.TransportError:
                    pass
                time.sleep(0.15)
            else:
                raise AssertionError("The disposable API did not become ready")
            yield client
    finally:
        process.terminate()
        process.wait(timeout=15)


def test_restart_preserves_tracking_history_and_evidence(tmp_path, monkeypatch):
    for key, value in {
        "ENV": "test",
        "DEMO_MODE": "false",
        "SEED_DEMO_DATA": "false",
        "SECRET_KEY": secrets.token_urlsafe(48),
        "ATTACHMENT_STORAGE": "database",
    }.items():
        monkeypatch.setenv(key, value)
    test_url = os.getenv("TEST_DATABASE_URL", "")
    monkeypatch.setenv(
        "DATABASE_URL",
        (
            test_url
            if test_url.startswith("postgres")
            else "sqlite:///" + (tmp_path / "durable.db").as_posix()
        ),
    )
    identity = {
        "email": f"restart-{secrets.token_hex(8)}@example.org",
        "password": secrets.token_urlsafe(22),
    }
    image = BytesIO()
    Image.new("RGB", (6, 4), "green").save(image, "PNG")
    raw = image.getvalue()
    with running_api() as client:
        assert client.get("/api/config").json()["demo"] is False
        response = (
            client.post("/api/auth/register", json={**identity, "name": "Restart test"})
            .raise_for_status()
            .json()
        )
        auth = {"Authorization": "Bearer " + response["access_token"]}
        case = (
            client.post(
                "/api/complaints",
                headers=auth,
                json={
                    "title": "Persistence check",
                    "description": "Fictional road repair case.",
                    "category": "Roads and potholes",
                },
            )
            .raise_for_status()
            .json()
        )
        path = "/api/complaints/" + case["tracking_id"]
        file = (
            client.post(
                path + "/attachments",
                headers=auth,
                files={"file": ("photo.png", raw, "image/png")},
            )
            .raise_for_status()
            .json()
        )
    with running_api() as restarted:
        response = (
            restarted.post("/api/auth/login", json=identity).raise_for_status().json()
        )
        auth = {"Authorization": "Bearer " + response["access_token"]}
        saved = restarted.get(path, headers=auth).raise_for_status().json()
        assert saved["id"] == case["id"]
        assert [event["event_type"] for event in saved["timeline"]] == [
            "COMPLAINT_REGISTERED",
            "EVIDENCE_ADDED",
        ]
        download = restarted.get(
            path + "/attachments/" + file["id"], headers=auth
        ).raise_for_status()
        assert (
            download.content == raw
            and sha256(download.content).hexdigest() == file["sha256"]
        )
        assert restarted.get(
            "/api/audit/" + case["id"] + "/verify", headers=auth
        ).json()["valid"]
