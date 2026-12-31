"""Run locally once. Never use a general GitHub token or log response headers."""

from getpass import getpass
import os
import time
from urllib.parse import urlsplit

import requests

TARGET = (
    "https://api.github.com/repos/heimweh17/court-lab/actions/workflows/scoreboard.yml"
)
NAME = os.environ.get("QSTASH_SCHEDULE_ID")
CRON = "CRON_TZ=America/New_York */15 0-1,8,10-23 * 1-4,11-12 *"
PAYLOAD = {"ref": "main", "inputs": {"trigger": "qstash"}}


def setup(root, token, pat, client=requests):
    if not NAME:
        raise ValueError("Set QSTASH_SCHEDULE_ID to the existing Court Lab schedule ID")
    url = urlsplit(root)
    if (
        url.scheme != "https"
        or url.netloc
        not in {
            "qstash.upstash.io",
            "qstash-us-east-1.upstash.io",
            "qstash-eu-central-1.upstash.io",
            "qstash-us-west-1.upstash.io",
        }
        or url.path not in ("", "/")
        or url.query
        or url.fragment
    ):
        raise ValueError("Use your HTTPS QStash service origin only")
    if not pat.startswith("github_pat_") or not token:
        raise ValueError("A Court Lab fine-grained PAT and QStash token are required")
    forward = {
        "Authorization": "Bearer " + pat,
        "Accept": "application/vnd.github+json",
    }
    check = client.get(TARGET, headers=forward, timeout=15, allow_redirects=False)
    if check.status_code != 200 or check.json()["state"] != "active":
        raise RuntimeError("Cannot access the Court Lab workflow")

    def recent():
        r = client.get(
            TARGET + "/runs?event=workflow_dispatch&per_page=10",
            headers=forward,
            timeout=15,
            allow_redirects=False,
        )
        if r.status_code != 200:
            raise RuntimeError("Cannot verify dispatched run")
        return {
            item["id"]: item
            for item in r.json()["workflow_runs"]
            if item["display_title"].endswith("· qstash")
        }

    previous = set(recent())
    headers = {
        "Authorization": "Bearer " + token,
        "Upstash-Retries": "3",
        "Upstash-Redact-Fields": "header[Authorization]",
        **{"Upstash-Forward-" + k: v for k, v in forward.items()},
    }
    for mode in ("publish", "schedules"):
        if mode == "schedules":
            for _ in range(60):
                time.sleep(5)
                done = [
                    v
                    for k, v in recent().items()
                    if k not in previous and v["status"] == "completed"
                ]
                if done:
                    if done[0]["conclusion"] != "success":
                        raise RuntimeError("Dispatch failed: " + done[0]["html_url"])
                    print("Verified", done[0]["html_url"])
                    break
            else:
                raise RuntimeError(
                    "No successful test dispatch in 5 minutes. Schedule not installed."
                )
            headers.update({"Upstash-Cron": CRON, "Upstash-Schedule-Id": NAME})
        result = client.post(
            root.rstrip("/") + "/v2/" + mode + "/" + TARGET + "/dispatches",
            headers=headers.copy(),
            json=PAYLOAD,
            timeout=20,
            allow_redirects=False,
        )
        if result.status_code not in (200, 201, 202):
            raise RuntimeError(f"QStash {mode} failed: HTTP {result.status_code}")
        if mode == "schedules" and result.json()["scheduleId"] != NAME:
            raise RuntimeError("Unexpected schedule identifier")
    print(NAME, "submitted. Check the qstash run and its next scheduled successor.")


if __name__ == "__main__":
    setup(
        os.environ.get("QSTASH_URL", "https://qstash.upstash.io"),
        os.environ.get("QSTASH_TOKEN") or getpass("QStash token: "),
        os.environ.get("COURT_DISPATCH_PAT")
        or getpass("Court Lab only, Actions read/write PAT: "),
    )
