"""Measure a running local demo API. Pass its uvicorn PID and HTTP origin."""

import argparse
from io import BytesIO
import os
import httpx
import psutil
from PIL import Image


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("pid", type=int)
    parser.add_argument("origin")
    args = parser.parse_args()
    process = psutil.Process(args.pid)

    def measure(label: str) -> None:
        print(f"{label}: {process.memory_info().rss / 1024**2:.1f} MiB")

    with httpx.Client(base_url=args.origin, timeout=45, trust_env=False) as http:
        measure("Before inference")
        login = http.post(
            "/api/auth/login",
            json={
                "email": os.environ["SMOKE_EMAIL"],
                "password": os.environ["SMOKE_PASSWORD"],
            },
        )
        login.raise_for_status()
        http.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        http.post(
            "/api/ai/classify-complaint",
            json={"description": "Water supply pipe is leaking"},
        ).raise_for_status()
        measure("After classifier")
        sample = BytesIO()
        Image.new("RGB", (1024, 1024), "gray").save(sample, "PNG")
        http.post(
            "/api/ai/analyze-image",
            files={"file": ("test.png", sample.getvalue(), "image/png")},
        ).raise_for_status()
        measure("After image analysis")


if __name__ == "__main__":
    main()
