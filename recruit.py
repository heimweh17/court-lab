"""RSCI observed-minute signal, retrospective research only."""

import html
import json
import re
import time
import unicodedata
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import requests

from form_study import adjust, metrics, paired

ROOT = Path("cache/rsci")
URL = "https://www.basketball-reference.com/awards/recruit_rankings_{}.html"


def name(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = re.sub(r"\s+(?:jr|sr|ii|iii|iv)\.?$", "", s.strip())
    return re.sub("[^a-z]", "", s)


def ranking(year):
    p = ROOT / f"{year}.html"
    if not p.exists():
        time.sleep(4)
        r = requests.get(
            URL.format(year),
            headers={
                "User-Agent": "CourtLab/0.1 (https://github.com/heimweh17/court-lab) requests"
            },
            timeout=25,
        )
        r.raise_for_status()
        p.write_bytes(r.content)
    s = p.read_text(encoding="utf8")
    matches = re.findall(
        r'data-stat="rank"[^>]*>T?(\d+)</th><td[^>]*data-stat="player"[^>]*>(.*?)</td>',
        s,
        re.DOTALL,
    )
    assert 90 <= len(matches) <= 115, (year, len(matches))
    data = {}
    for n, t in matches:
        player = name(html.unescape(re.sub("<[^>]+>", "", t)).replace("(college)", ""))
        data[player] = int(n) if player not in data else None
    return data


def block():
    ROOT.mkdir(exist_ok=True)
    parts = []
    seen = {}
    for y in range(2014, 2027):
        rows = json.loads(Path(f"cache/{y}.json").read_text())
        A = np.zeros((len(rows), 6))
        parts.append(A)
        if y < 2016:
            continue
        ranks = ranking(y - 1)
        box = pq.read_table(
            f"cache/player_box_{y}.parquet",
            columns=[
                "game_id",
                "team_id",
                "athlete_id",
                "athlete_display_name",
                "minutes",
            ],
        )
        group = defaultdict(list)
        for i, t, a, n, m in zip(*(c.to_pylist() for c in box.columns)):
            if a and n and m and 0 < m <= 70:
                group[i, t].append((a, n, m))
        sums = defaultdict(lambda: np.zeros(7))
        for _, daily in groupby(enumerate(rows), lambda item: item[1][1]):
            batch = list(daily)
            for j, (_, _, _, h, a, *_) in batch:
                u, v = sums[h], sums[a]
                if u[0] and v[0]:
                    A[j] = u[1:] / u[0] - v[1:] / v[0]
            for _, (_, _, i, h, a, *_) in batch:
                for t in (h, a):
                    players = group[i, t]
                    if not 185 <= sum(m for _, _, m in players) <= 355:
                        continue
                    for player, n, m in players:
                        sums[t][0] += m
                        if player not in seen:
                            seen[player] = (y, ranks.get(name(n)))
                        first, r = seen[player]
                        if r:
                            val = (101 - r) / 100
                            sums[t][1:] += m * np.array(
                                [
                                    1,
                                    val,
                                    r <= 10,
                                    first == y,
                                    val * (first == y),
                                    (r <= 10) * (first == y),
                                ]
                            )
        print(y, sum((A != 0).any(1)), flush=True)
    return np.vstack(parts)


def run():
    features = block()
    np.save("cache/rsci.npy", features)
    cache = np.load("cache/form-study.npz")
    yr, d, y, base = [cache[k] for k in ("yr", "d", "y", "b")]
    assert yr.max() == 2026 and len(yr) == len(features)
    polls = np.load("cache/third.npy")[: len(yr)]
    progress = np.load("cache/minutes.npz")["n"][: len(yr), None]
    folds = range(2019, 2027)
    rotation = adjust(cache["1"][:, 2:6], base, yr, y, 1000, 3, folds)
    benchmark = adjust(
        polls[:, :3] * np.exp(-progress / 2), rotation, yr, y, 1000, 0, folds
    )
    dev = (yr >= 2019) & (yr <= 2025)
    best = np.inf
    lines = []
    for label, X in [
        ("any", features[:, :1]),
        ("rank", features[:, 1:2]),
        ("elite", features[:, 2:3]),
        ("rookies", features[:, 3:]),
        ("all", features),
    ]:
        for scale in (3, 10, 30, 10000):
            for reg in (100, 1000, 10000):
                F = X * np.exp(-progress / scale)
                pred = adjust(F, benchmark, yr, y, reg, 0)
                loss = metrics(y[dev], pred[dev])[1]
                lines.append((loss, label, scale, reg))
                if loss < best:
                    best = loss
                    chosen = (F, reg)
    F, reg = chosen
    pred = adjust(F, benchmark, yr, y, reg, 0, folds, True)
    print(sorted(lines)[:6])
    for k, mask in [
        ("validation", dev),
        ("diagnostic", yr == 2026),
        ("affected", dev & (features != 0).any(1)),
    ] + [(yr0, yr == yr0) for yr0 in range(2019, 2026)]:
        print(
            k,
            metrics(y[mask], benchmark[mask]),
            metrics(y[mask], pred[mask]),
            paired(y[mask], benchmark[mask], pred[mask], d[mask])
            if isinstance(k, str)
            else "",
        )
    Path("cache/rsci-results.json").write_text(json.dumps(sorted(lines)))


if __name__ == "__main__":
    run()
