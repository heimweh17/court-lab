"""Combine preseason hires, recruiting and previous absences. No 2027 outcomes."""

import json
from itertools import product
from pathlib import Path

import numpy as np

from coach import build
from form_study import adjust, metrics, paired
from study import load


def run():
    c = np.load("cache/availability.npz")
    yr, d, y, b, X = [c[k] for k in ("yr", "d", "y", "b", "X")]
    _, g = load(2026)
    assert len(g) == len(b)
    n = np.load("cache/minutes.npz")["n"][: len(b), None]
    hires = build(g, yr)[0][:, :2] * np.exp(-n / 10)
    recruits = np.load("cache/rsci.npy")[:, :1] * np.exp(-n / 30)
    dev = (yr >= 2019) & (yr <= 2025)
    assert metrics(y[dev], b[dev])[1] == 0.528306
    table = {}
    sets = {
        "CR": np.c_[hires, recruits],
        "CA": np.c_[hires, X[:, :12]],
        "RA": np.c_[recruits, X[:, :12]],
        "CRA": np.c_[hires, recruits, X[:, :12]],
        "coupled": np.c_[
            hires, recruits, X[:, :12], hires * abs(recruits), recruits * abs(X[:, 0:1])
        ],
    }
    for key, k, h in product(sets, [100, 1000, 10000], [0, 3]):
        pred = adjust(sets[key], b, yr, y, k, h)
        table[key, k, h] = metrics(y[dev], pred[dev])
    w = min(table, key=lambda key: table[key][1])
    p = adjust(sets[w[0]], b, yr, y, *w[1:], range(2019, 2027), True)
    out = {"winner": w, "all": {str(k): v for k, v in table.items()}}
    for key, m in [("validation", dev), ("diagnostic", yr == 2026)]:
        out[key] = [
            metrics(y[m], b[m]),
            metrics(y[m], p[m]),
            paired(y[m], b[m], p[m], d[m]),
        ]
        print(w, key, out[key])
    Path("analysis/joint.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    run()
