"""Check the public portal, API, database revision and browser origin after a release."""

import argparse
import json
import time
from html.parser import HTMLParser
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


class PortalVersion(HTMLParser):
    release: str | None = None

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "meta" and values.get("name") == "jansetu-release":
            self.release = values.get("content")


def check(api: str, web: str, commit: str):
    def read(path):
        with urlopen(api + path, timeout=25) as response:
            return json.load(response)

    config = read("/api/config")
    if config.get("environment") != "production" or config.get("demo") is not False:
        raise ValueError("API environment")
    if read("/health").get("status") != "ok" or read("/ready").get("status") != "ready":
        raise ValueError("API readiness")
    if read("/api/transparency").get("data_mode") != "operational":
        raise ValueError("Public reporting mode")
    page = PortalVersion()
    with urlopen(web + "/?release=" + commit, timeout=25) as response:
        page.feed(response.read().decode())
    if config.get("release") != commit or page.release != commit:
        raise ValueError("Waiting for matching portal and API revisions")
    preflight = Request(
        api + "/api/complaints",
        method="OPTIONS",
        headers={
            "Origin": web,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    with urlopen(preflight, timeout=15) as response:
        if response.headers.get("Access-Control-Allow-Origin") != web:
            raise ValueError("Portal origin")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api")
    parser.add_argument("web")
    parser.add_argument("commit")
    parser.add_argument(
        "--wait", type=int, default=0, help="Seconds to allow for provider builds"
    )
    args = parser.parse_args()
    if not all(urlsplit(url).scheme == "https" for url in (args.api, args.web)):
        parser.error("Supply HTTPS origins")
    end = time.monotonic() + args.wait
    while True:
        try:
            check(args.api.rstrip("/"), args.web.rstrip("/"), args.commit)
        except (URLError, TimeoutError, ValueError) as error:
            if time.monotonic() >= end:
                raise SystemExit(f"Release check failed: {error}") from None
            time.sleep(10)
        else:
            print(
                f"Verified portal, API, schema readiness, reporting and CORS at {args.commit}."
            )
            return


if __name__ == "__main__":
    main()
