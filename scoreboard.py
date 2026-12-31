"""Fast score snapshots. No changes to ratings, game IDs or locks."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ET = ZoneInfo("America/New_York")
URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/scoreboard"


def fetch(day):
    session = requests.Session()
    session.mount(
        "https://",
        HTTPAdapter(
            max_retries=Retry(
                total=2, backoff_factor=1, status_forcelist=(429, 502, 503, 504)
            )
        ),
    )
    r = session.get(
        URL,
        params={"groups": 50, "limit": 500, "dates": day.replace("-", "")},
        timeout=20,
    )
    r.raise_for_status()
    return r.json()["events"]


def parse(e, g):
    d, i, h, a, v = g[:5]
    c = e["competitions"][0]
    sides = {s["homeAway"]: s for s in c["competitors"]}
    pair = [sides[k] for k in ("home", "away")]
    if (
        int(e["id"]) != i
        or [int(s["team"]["id"]) for s in pair] != [h, a]
        or c.get("neutralSite") != bool(not v)
    ):
        return
    if datetime.fromisoformat(c["date"]).astimezone(ET).date().isoformat() != d:
        return
    status = e["status"]
    final = status["type"]["name"] == "STATUS_FINAL"
    if not final and status["type"]["state"] != "in":
        return
    x, z = [int(s["score"]) for s in pair]
    n = int(status["period"])
    if min(x, z) < 0 or n < 1 or final and (x == z or n < 2):
        return
    lines = [[int(p["value"]) for p in s.get("linescores", [])] for s in pair]
    if not all(
        len(line) == n and sum(line) == total for line, total in zip(lines, [x, z])
    ):
        lines = []
    return {
        "key": g[:5],
        "score": [x, z],
        "final": final,
        "lines": lines,
        "period": n,
        "clock": status.get("displayClock", ""),
    }


def main():
    now = datetime.now(UTC)
    today = now.astimezone(ET).date()
    games = json.loads(Path("site/2027.json").read_text())["games"]
    path = Path("site/live.json")
    old = json.loads(path.read_text())
    active = {str(g[1]): g for g in games if g[5] is None}
    out = {i: r for i, r in old.items() if i in active and active[i][:5] == r["key"]}
    for lag in range(3):
        day = str(today - timedelta(days=lag))
        expected = {i: g for i, g in active.items() if g[0] == day}
        if not expected and not any(g[0] < day and k not in out for k,g in active.items()):
            continue
        events = fetch(day)
        if not events and expected:
            raise ValueError("Empty scoreboard for " + day)
        for event in events:
            i = event["id"]
            if i not in expected:
                if i in active and active[i][0] != day:
                    revised = [day, *active[i][1:]]
                    if parse(event, revised):
                        print(f"::warning::Schedule moved {i}: {active[i][0]} -> {day}")
                        Path("schedule-drift").touch()
                continue
            result = parse(event, expected[i])
            if not result:
                continue
            prev = out.get(i, {})
            if prev.get("final") and not result["final"]:
                continue
            if not result["final"] and result["period"] < prev.get("period", 0):
                continue
            if not result["final"] or result != {
                k: v for k, v in prev.items() if k != "at"
            }:
                out[i] = {**result, "at": now.isoformat(timespec="seconds")}
    if old != out:
        path.write_text(json.dumps(out, sort_keys=True, indent=2) + "\n")
    print(len(out), "recent scores")


if __name__ == "__main__":
    main()
