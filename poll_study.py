"""Dated preseason vote signal with and without last-game rotation adjustments."""

import json
from pathlib import Path

import numpy as np

from form_study import adjust, metrics, paired


def run():
    cache = np.load("cache/form-study.npz")
    yr, d, y, base = [cache[k] for k in ("yr", "d", "y", "b")]
    polls = np.load("cache/third.npy")[: len(yr)]
    progress = np.load("cache/minutes.npz")["n"][: len(yr), None]
    shift = cache["1"][:, 2:6]
    dev = (yr >= 2019) & (yr <= 2025)
    designs = {}
    for horizon in (2, 5, 12, 24, 10000):
        decay = np.exp(-progress / horizon)
        for i, X in enumerate(
            [
                polls[:, :1],
                polls,
                polls[:, :3],
                np.c_[polls, polls[:, :3] * progress / 30],
            ]
        ):
            for penalty in [100, 1000, 10000]:
                designs[f"{horizon}/{i}/{penalty}"] = (X * decay, penalty)
    report = {}
    for key, (X, penalty) in designs.items():
        pred = adjust(X, base, yr, y, penalty, 0)
        report[key] = metrics(y[dev], pred[dev])
    winner = min(report, key=lambda k: report[k][1])
    X, penalty = designs[winner]
    print(winner, report[winner], flush=True)
    rotation = adjust(shift, base, yr, y, 1000, 3, range(2019, 2027))
    result = {"configurations": report, "selected": winner}
    for name, b in [("blend", base), ("shift", rotation)]:
        pred = adjust(X, b, yr, y, penalty, 0, range(2019, 2027), True)
        for k, mask in [
            ("validation", dev),
            ("diagnostic", yr == 2026),
            ("votes", dev & (polls[:, 0] != 0)),
        ]:
            row = [
                metrics(y[mask], b[mask]),
                metrics(y[mask], pred[mask]),
                paired(y[mask], b[mask], pred[mask], d[mask]),
            ]
            result[name + "_" + k] = row
            print(name, k, row)
    Path("analysis/poll-study.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    run()
