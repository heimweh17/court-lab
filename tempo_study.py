"""Regulation pace and score climate, built before every game date."""

import json
from collections import defaultdict
from itertools import groupby
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from challenge import inputs, mae, predict
from model import read


def construct():
    out = []
    prior = {}
    for year in range(2014, 2027):
        _, games = read(year)
        stats = defaultdict(list)
        league = []
        for day, group in groupby(games, key=lambda g: g[0]):
            batch = list(group)
            climate = (sum(league) + 144 * 100) / (100 + len(league))

            def profile(t, stats=stats, prior=prior):
                hist = stats[t]
                base = prior.get(t, np.zeros(4))
                return [
                    (np.sum(hist[-n:], axis=0) + k * base) / (min(len(hist), n) + k)
                    for n, k in [(40, 6), (6, 3), (12, 6)]
                ]

            for _, i, h, a, *_ in batch:
                H, A = np.asarray(profile(h)), np.asarray(profile(a))
                out.append([i, climate - 144, *(H + A).ravel(), *abs(H - A).ravel()])
            for _, i, h, a, v, x, z, pos, _, ok, ot in batch:
                if x is None:
                    continue
                league.append(x + z)
                if not ok:
                    continue
                pace = pos * 40 / (40 + 5 * ot)
                if ot:
                    continue
                for t, p, q in [(h, x, z), (a, z, x)]:
                    stats[t].append(
                        [
                            pace - 69,
                            p * 100 / pace - 104,
                            q * 100 / pace - 104,
                            p + q - climate,
                        ]
                    )
        prior = {t: 0.6 * np.mean(hist, axis=0) for t, hist in stats.items() if hist}
    return np.asarray(out)


def study():
    yr, _, ids, scores, _, totals, _ = inputs()
    extra = construct()
    yr = yr[yr <= 2026]
    assert np.array_equal(ids[: len(yr)], extra[:, 0])
    target = scores[: len(yr)].sum(1)
    base = totals["full"][: len(yr)]
    features = {
        "original": base,
        "climate": np.c_[base, extra[:, 1]],
        "regulation": np.c_[base, extra[:, 2:6]],
        "recent": np.c_[base, extra[:, 1:14]],
        "all": np.c_[base, extra[:, 1:]],
    }
    results = {}
    chosen = None
    for y in range(2019, 2027):
        tr, te = yr < y, yr == y
        for key, x in features.items():
            for config in ["tree", "shallow", 1, 100, 1000, "discount"]:
                name = f"{key}/{config}"
                if chosen and name not in ("original/tree", chosen):
                    continue
                if config in ("tree", "shallow"):
                    m = HistGradientBoostingRegressor(
                        max_leaf_nodes=7 if config == "tree" else 4,
                        min_samples_leaf=100,
                        learning_rate=0.07,
                        max_iter=100,
                        early_stopping=False,
                        random_state=42,
                    )
                    pred = m.fit(x[tr], target[tr]).predict(x[te])
                else:
                    pred = predict(
                        x,
                        tr,
                        te,
                        target,
                        100 if config == "discount" else config,
                        weights=2.0 ** ((yr - y + 1) / 3)
                        if config == "discount"
                        else None,
                    )
                results.setdefault(name, []).append(pred)
        print(y, flush=True)
        if y == 2025:
            dev = (yr >= 2019) & (yr <= 2025)
            validation = {
                k: mae(target[dev], np.concatenate(v)) for k, v in results.items()
            }
            assert abs(validation["original/tree"] - 13.246285) < 0.00001
            chosen = min(validation, key=validation.get)
    report = {
        "winner": chosen,
        "mae": validation,
        "diagnostic": {
            k: mae(target[te], results[k][-1]) for k in ("original/tree", chosen)
        },
    }
    print(chosen, validation[chosen], report["diagnostic"])
    Path("analysis/tempo.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    study()
