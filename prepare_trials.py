"""Build the same input rows for win, margin and total forecasts."""

import json
from pathlib import Path

import numpy as np

from model import replay
from rotation_study import rotations


def prepare():
    rows = []
    points = []

    def observe(y, day, batch, state, post):
        if post:
            return
        for _, i, h, a, v, *_ in batch:
            H, A = state[h], state[a]
            points.append(
                [
                    i,
                    H[0][64],
                    -A[1][64],
                    A[0][64],
                    -H[1][64],
                    H[6] / (5 + H[3]) + A[6] / (5 + A[3]),
                    *(H[7] / (5 + H[3]) + A[7] / (5 + A[3])),
                ]
            )

    for _, _, info, x in replay(2027, observe, 2014):
        rows.extend(info)
        year = info[0][0]
        Path(f"cache/{year}.json").write_text(json.dumps(info))
        np.save(f"cache/{year}", x)
    np.save("cache/scoring.npy", np.asarray(points))
    p, n, _ = rotations(rows)
    np.savez("cache/minutes.npz", p=p, n=n)


if __name__ == "__main__":
    prepare()
