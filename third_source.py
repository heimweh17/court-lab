"""Preseason-only poll points from the ESPN Core archive, AP and coaches.
Run after model.py. Never use linked records, trend or season result fields.
"""

import hashlib
import json
import re
from pathlib import Path

import numpy as np
import requests

SOURCE = "https://sports.core.api.espn.com/v2/sports/basketball/leagues/mens-college-basketball/seasons/{year}/types/2/weeks/1/rankings/{poll}"
RAW = Path("cache/preseason")
COLUMNS = ["consensus_root", "consensus_points", "consensus_log", "ap_minus_coaches"]


def read_poll(year, poll, opening):
    url = SOURCE.format(year=year, poll=poll)
    path = RAW / f"{year}-{poll}.json"
    if not path.exists():
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        path.write_bytes(r.content)
    raw = path.read_bytes()
    d = json.loads(raw)
    assert d["season"]["year"] == year and d["type"] == {1: "ap", 2: "usa"}[poll]
    assert (
        d["occurrence"]["displayValue"] == "Preseason"
        and d["occurrence"]["number"] == 1
    )
    published = d.get("date", "")[:10]
    if not published:
        return {}, {"url": url, "date": None}
    assert str(year - 1) + "-07-01" <= published < opening
    points = {}
    for row in d["ranks"] + d["others"]:
        t = int(re.search(r"/teams/(\d+)", row["team"]["$ref"])[1])
        assert t not in points and row["points"] >= 0
        points[t] = row["points"]
    # Normalize each poll by its leader to remove ballot-count differences.
    maximum = max(points.values())
    return {t: p / maximum for t, p in points.items()}, {
        "url": url,
        "date": published,
        "sha256": hashlib.sha256(raw).hexdigest(),
    }


def transform(ap, coaches, t):
    a, b = ap.get(t, 0), coaches.get(t, 0)
    p = 0.5 * (a + b)
    return np.array([np.sqrt(p), p, np.log1p(100 * p), a - b])


def build():
    RAW.mkdir(exist_ok=True)
    parts = []
    info = {}
    for y in range(2014, 2028):
        rows = json.loads(Path(f"cache/{y}.json").read_text())
        opening = min(r[1] for r in rows)
        if y < 2017:
            ap, coaches, am, cm = {}, {}, None, None
        else:
            ap, am = read_poll(y, 1, opening)
            coaches, cm = read_poll(y, 2, opening)
        # A missing publication date disqualifies a poll entirely.
        if not coaches:
            coaches = ap
        if not ap:
            ap = coaches
        teams = {t: transform(ap, coaches, t) for row in rows for t in row[3:5]}
        block = np.vstack([teams[r[3]] - teams[r[4]] for r in rows])
        affected = int((block[:, 0] != 0).sum())
        info[y] = {
            "opening": opening,
            "ap": am,
            "coaches": cm,
            "games": len(rows),
            "affected": affected,
        }
        print(y, opening, affected, flush=True)
        parts.append(block)
    np.save("cache/third.npy", np.vstack(parts))
    Path("cache/third.json").write_text(
        json.dumps({"columns": COLUMNS, "years": info}, indent=2)
    )


if __name__ == "__main__":
    build()
