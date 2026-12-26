"""Expanding-season prediction of scores. Does not change published probabilities."""

import json
from pathlib import Path
import numpy as np
from model import replay
from publish import save


def study():
    idx = json.loads(Path("production.json").read_text())["rating"]
    data = []

    def observe(y, day, batch, state, post):
        if post:
            return
        for _, i, h, a, v, x, z, *_ in batch:
            if x is None:
                continue
            H, A = state[h], state[a]
            for t, u, home, score in [(H, A, v, x), (A, H, -v, z)]:
                data.append(
                    [
                        y,
                        score,
                        1,
                        t[0][idx],
                        -u[1][idx],
                        home,
                        t[6] / (5 + t[3]) + u[6] / (5 + u[3]),
                    ]
                )

    for _ in replay(2026, observe, observe_from=2014):
        pass
    y, s, *cols = np.array(data).T
    X = np.array(cols).T
    results = {}
    for name, k in [("Court", 4), ("With tempo", 5)]:
        pred = np.zeros_like(s)
        for yr in range(2019, 2027):
            train = y < yr
            w = np.linalg.lstsq(X[train, :k], s[train], rcond=None)[0]
            pred[y == yr] = X[y == yr, :k] @ w
        results[name] = [
            round(float(np.abs(s - pred)[mask].mean()), 4)
            for mask in [(y >= 2019) & (y < 2026), y == 2026]
        ]
    print(results, w)
    save("points", dict(mae=results, weights=w.tolist()))


if __name__ == "__main__":
    study()
