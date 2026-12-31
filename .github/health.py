"""Independent heartbeat for score, formal and challenger jobs."""

from datetime import datetime, timedelta
from pathlib import Path
import os
import json
from backstop import ET, gh


def status(name, since):
    repo = os.environ["GITHUB_REPOSITORY"]
    url = f"repos/{repo}/actions/workflows/{name}.yml/runs?branch=main&per_page=30"
    runs = json.loads(gh("api", url))["workflow_runs"]
    for run in runs:
        if run["status"] != "completed":
            return "pending"
        if run["conclusion"] == "success":
            if datetime.fromisoformat(run["created_at"]) >= since:
                return "ok"
            break
    return "late"


def check(now):
    issues = []
    ratings = json.loads(Path("site/2027.json").read_text())
    if not 2026 <= now.year <= 2027 or now.date().isoformat() > "2027-04-30":
        raise RuntimeError("Season boundary reached. Roll over before resuming.")
    if status("scoreboard", now - timedelta(minutes=100)) == "late":
        gh(
            "workflow",
            "run",
            "scoreboard.yml",
            "--ref",
            "main",
            "-f",
            "trigger=watchdog",
        )
        issues.append("Score feed heartbeat missing. Queued recovery.")
    end = now.date() - timedelta(days=now.weekday() + 1)
    weekly_due = now.weekday() != 0 or now.hour >= 16
    missing = weekly_due and not Path(f"analysis/weekly/{end}.json").exists()
    overdue = [
        g[1]
        for g in ratings["games"]
        if not g[5] and g[0] < str(now.date() - timedelta(days=1))
    ]
    refresh = status("refresh", now - timedelta(hours=26))
    shadow = status("shadow", now - timedelta(hours=30))
    if (
        refresh != "pending"
        and shadow != "pending"
        and ("late" in (refresh, shadow) or overdue or missing)
    ):
        # Recreate the matching input artifact and trigger the downstream jobs.
        gh("workflow", "run", "refresh.yml", "--ref", "main", "-f", "trigger=watchdog")
        issues.append(
            f"Queued recovery. Ratings={refresh}, model={shadow}, "
            f"missing week={missing}, unresolved games={overdue[:10]}"
        )
    for issue in issues:
        print("::error::" + issue)
    print(
        "Through", ratings["through"], "week", end, "formal", refresh, "shadow", shadow
    )
    if issues:
        raise SystemExit(1)


if __name__ == "__main__":
    check(datetime.now(ET))
