"""Independent scoreboard spot checks. Never joins the training features."""

from pathlib import Path
import json
import requests
import time

s = json.loads(Path("site/2026.json").read_text())
out = {}
for d in [
    "2025-11-04",
    "2026-01-17",
    "2026-03-19",
    "2026-03-20",
    "2026-04-04",
    "2026-04-06",
]:
    time.sleep(0.5)
    url = "https://ncaa-api.henrygd.me/scoreboard/basketball-men/d1/" + d.replace(
        "-", "/"
    )
    r = requests.get(url, timeout=25)
    r.raise_for_status()
    index = {}
    for entry in r.json()["games"]:
        g = entry["game"]
        if g["gameState"] != "final":
            continue
        names = {
            g[k]["names"]["short"].upper(): int(g[k]["score"]) for k in ["home", "away"]
        }
        if len(names) == 2:
            index.setdefault(tuple(sorted(names)), []).append(names)
    same = compared = total = 0
    for day, i, h, a, v, x, z, *_ in s["games"]:
        if day != d:
            continue
        total += 1
        scores = {s["teams"][str(t)][0].upper(): b for t, b in [(h, x), (a, z)]}
        hit = index.get(tuple(sorted(scores)), [])
        if len(hit) == 1:
            compared += 1
            same += hit[0] == scores
    out[d] = dict(tracked=total, matched=compared, agree=same)
    print(d, out[d], flush=True)
Path("analysis/crosscheck.json").write_text(json.dumps(out, indent=2))
