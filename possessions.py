"""Competitive-play features from SportsDataverse ESPN event data.
Run after model.py. Data from 2019 onward; no lines or win probabilities used.
"""

import hashlib
import json
import sys
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests

ROOT = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download/espn_mens_college_basketball_pbp/"
NAMES = [
    "competitive_margin",
    "shot_expected_margin",
    "dunks",
    "rim_attempts",
    "threes",
    "transition_attempts",
    "assisted_makes",
    "live_turnovers",
    "blocked_shots",
    "second_chance_attempts",
    "ft_surplus",
    "three_surplus",
]
RAW = Path("cache/pbp")


def source(year):
    path = RAW / f"play_by_play_{year}.parquet"
    if not path.exists() or str(year) in sys.argv:
        response = requests.get(ROOT + path.name, timeout=120)
        response.raise_for_status()
        assert response.content[:4] == response.content[-4:] == b"PAR1"
        path.write_bytes(response.content)
    return path


def aggregate(path):
    cols = "game_id team_id home_team_id away_team_id is_field_goal is_free_throw scoring_play score_value shot_family is_garbage_time is_transition is_assisted is_live_ball_turnover is_blocked is_second_chance_play"
    t = pq.read_table(path, columns=cols.split())

    def c(name):
        return t[name].to_numpy()

    def flag(name):
        return pc.fill_null(t[name], False).to_numpy()

    games, idx, index = np.unique(c("game_id"), return_index=True, return_inverse=True)
    team = c("team_id")
    home = c("home_team_id")
    away = c("away_team_id")
    loc = 2 * index.ravel() + (team == away)
    valid = (team == home) | (team == away)

    def tally(mask):
        return np.bincount(loc, weights=mask * valid, minlength=2 * len(games)).reshape(
            -1, 2
        )

    pts = np.nan_to_num(c("score_value"))
    pts_scored = pts * flag("scoring_play")
    full = tally(pts_scored)
    comp = ~flag("is_garbage_time")
    fg = flag("is_field_goal") & comp
    ft = flag("is_free_throw") & comp

    def family(name):
        return fg & pc.fill_null(pc.equal(t["shot_family"], name), False).to_numpy()

    dunk = family("dunk")
    rim = dunk | family("layup") | family("tip")
    three = fg & (pts == 3)
    # Fixed coarse priors, not estimated from the test season.
    expected = 0.78 * fg + 0.24 * three + 0.37 * rim + 0.55 * dunk + 0.72 * ft
    events = [
        pts_scored * comp,
        expected,
        dunk,
        rim,
        three,
        fg & flag("is_transition"),
        fg & flag("is_assisted"),
        comp & flag("is_live_ball_turnover"),
        fg & flag("is_blocked"),
        fg & flag("is_second_chance_play"),
        ft * (pts_scored - 0.72),
        three * (pts_scored - 1.02),
    ]
    volume = tally(fg)
    out = np.stack([tally(x) for x in events], axis=-1)
    # Scale both teams by a common number of live field goal attempts.
    diff = (out[:, 0] - out[:, 1]) * 110 / np.maximum(60, volume.sum(axis=1))[:, None]
    return {
        i: (h, a, x, z, f)
        for i, h, a, (x, z), f, v in zip(
            games, home[idx], away[idx], full, diff, volume
        )
        if v.min() >= 20
    }


def roll(rows, events):
    sums = defaultdict(lambda: np.zeros(len(NAMES)))
    count = defaultdict(int)
    data = np.zeros((len(rows), len(NAMES)))
    used = covered = 0
    for _, pairs in groupby(enumerate(rows), lambda pair: pair[1][1]):
        day = list(pairs)
        for j, (_, _, _, h, a, *_) in day:
            if count[h] and count[a]:
                data[j] = sums[h] / (count[h] + 5) - sums[a] / (count[a] + 5)
                covered += 1
        for _, (_, _, i, h, a, _, x, z, _) in day:
            e = events.get(i)
            if not e or e[:4] != (h, a, x, z):
                continue
            used += 1
            sums[h] += e[4]
            sums[a] -= e[4]
            count[h] += 1
            count[a] += 1
    return data, used, covered


def build():
    RAW.mkdir(exist_ok=True)
    chunks = []
    metadata = {}
    for year in range(2014, 2028):
        rows = json.loads(Path(f"cache/{year}.json").read_text())
        if year < 2019:
            chunks.append(np.zeros((len(rows), len(NAMES))))
            continue
        path = source(year)
        block, used, covered = roll(rows, aggregate(path))
        assert np.isfinite(block).all()
        chunks.append(block)
        metadata[year] = {
            "n": len(rows),
            "valid": used,
            "both": covered,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
        print(year, len(rows), used, covered, np.round(block.std(0), 2), flush=True)
    np.save("cache/pbp.npy", np.vstack(chunks))
    Path("cache/pbp.json").write_text(
        json.dumps({"columns": NAMES, "years": metadata}, indent=2)
    )


if __name__ == "__main__":
    build()
