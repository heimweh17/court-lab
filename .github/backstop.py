"""Recover missed dispatches without rerunning the model on every score tick."""

import json
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import time
import urllib.request

ET = ZoneInfo("America/New_York")


def gh(*args):
    for attempt in range(3):
        try:
            return subprocess.check_output(["gh", *args])
        except subprocess.CalledProcessError:
            if attempt == 2:
                raise
            time.sleep(3 * (attempt + 1))


def ensure(name, since, cooldown):
    repo = os.environ["GITHUB_REPOSITORY"]
    runs = json.loads(
        gh(
            "api",
            f"repos/{repo}/actions/workflows/{name}.yml/runs?branch=main&per_page=12",
        )
    )["workflow_runs"]
    for r in runs:
        start = datetime.fromisoformat(r["created_at"])
        if r["status"] != "completed" or start > now - timedelta(minutes=cooldown):
            return
        if since and r["conclusion"] == "success" and start >= since:
            return
    print(f"Recovering {name}")
    gh("workflow", "run", name + ".yml", "--ref", "main")


def behind():
    # Only compare a committed tree. Never deploy an unpushed local feed.
    if subprocess.check_output(["git", "status", "--porcelain", "--", "site"]):
        return False
    for file in ("live.json", "2027.json"):
        url = f"https://heimweh17.github.io/court-lab/{file}?check={os.environ['GITHUB_RUN_ID']}"
        try:
            with urllib.request.urlopen(url, timeout=15) as response:
                if json.load(response) != json.loads(Path("site", file).read_text()):
                    return True
        except (OSError, ValueError) as e:
            print("::warning::Could not check Pages", e)
            return True
    return False


if __name__ == "__main__":
    now = datetime.now(ET)
    start = now.replace(hour=7, minute=0, second=0, microsecond=0)
    if Path("published-scores").exists():
        # A concurrent deployment can have checked out main before this push.
        gh("workflow", "run", "pages.yml", "--ref", "main")
    elif behind():
        ensure("pages", None, 5)
    if now >= start + timedelta(minutes=50):
        until = None if Path("schedule-drift").exists() else start
        ensure("refresh", until, 120 if until is None else 60)
