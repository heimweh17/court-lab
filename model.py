import pyarrow.parquet as pq
from itertools import product, groupby
from pathlib import Path
import numpy as np
import json
from datetime import date
from scipy.special import expit


def read(y):
    def rows(name, cols):
        return pq.read_table(
            f"cache/{name}_{y}.parquet", columns=cols.split()
        ).to_pylist()

    boxes = {}
    for b in rows(
        "team_box",
        "game_id team_id field_goals_attempted free_throws_attempted offensive_rebounds total_turnovers field_goals_made three_point_field_goals_made",
    ):
        i, t, f, a, r, v, m, h = b.values()
        if None not in (f, a, r, v, m, h) and f > 0:
            boxes[i, t] = (
                f + 0.475 * a - r + v,
                100 * (m + 0.5 * h) / f,
                v,
                r,
                100 * a / f,
                a,
            )
    teams = {}
    games = []
    for g in rows(
        "mbb_schedule",
        "game_id game_date home_id away_id home_conference_id away_conference_id neutral_site home_score away_score status_type_name home_location away_location home_abbreviation away_abbreviation home_color away_color status_period",
    ):
        i, d, h, a, hc, ac, n, x, z, status, hn, an, ha, aa, col, c2, period = (
            g.values()
        )
        if not (hc and ac and h > 0 and a > 0 and h != a and n != None):
            continue
        final = status == "STATUS_FINAL"
        if not final and status != "STATUS_SCHEDULED":
            continue
        if final and (not x or not z or x == z):
            continue
        teams[h] = [hn, ha, col]
        teams[a] = [an, aa, c2]
        bh, ba = boxes.get((i, h)), boxes.get((i, a))
        valid = bool(bh and ba and all(43 < b[0] < 120 for b in [bh, ba]))
        poss = (bh[0] + ba[0]) / 2 if valid else 69
        factors = np.subtract(bh[1:], ba[1:]) if valid else np.zeros(5)
        games.append(
            (
                str(d),
                i,
                h,
                a,
                int(not n),
                x if final else None,
                z if final else None,
                poss,
                factors,
                valid,
                max(0, (period or 2) - 2),
            )
        )
    assert len(set(g[1] for g in games)) == len(games)
    return teams, sorted(games)


# Per-game online filters. One update for each side of the ball.
grid = list(
    product(
        ["points", "eff", "robust"],
        [0.25, 0.55, 0.8],
        [3, 8, 16],
        [0.035, 0.08],
        [2.0, 3.6],
    )
)
carry, k, floor, home = np.array([g[1:] for g in grid]).T
points = np.array([g[0] == "points" for g in grid])
robust = np.array([g[0] == "robust" for g in grid])
K = np.array([12, 24, 48] * 3)
ret = np.repeat([0.35, 0.6, 0.85], 3)


def replay(last=2027, observe=None, observe_from=2026):
    prior = {}
    for y in range(2014, last + 1):
        teams, games = read(y)
        state = {}
        for t in teams:
            o, d, e = prior.get(t, (0, 0, 0))[:3]
            state[t] = [carry * o, carry * d, ret * e, 0, 0, 0, 0, np.zeros(5), 0, 0]
        X = []
        info = []
        for day, batch in groupby(games, key=lambda g: g[0]):
            batch = list(batch)
            if observe and y >= observe_from:
                observe(y, day, batch, state, False)
            now = date.fromisoformat(day).toordinal()
            for g in batch:
                _, i, h, a, v, x, z, p, f, ok, ot = g
                H, A = state[h], state[a]

                def extra(s):
                    o, d, e, n, m, w, pace, fac, prev, l = s
                    return np.r_[
                        o + d,
                        e,
                        m / (n + 5),
                        fac / (n + 5),
                        min(7, now - prev),
                        pace / (n + 5),
                    ]

                diff = extra(H) - extra(A)
                X.append(np.r_[v, diff, v * min(H[3], A[3]) / 30])
                info.append([y, day, i, h, a, v, x, z, ok])
            for _, i, h, a, v, x, z, p, f, ok, ot in batch:
                if x is None:
                    continue
                H, A = state[h], state[a]
                delta = K * ((x > z) - expit((H[2] - A[2] + 85 * v) / 174))

                def residual(s, r, b, c):
                    target = np.where(points, b * 100 / 69, b * 100 / p) - 104
                    err = target - s[0] + r[1] - c * home * 50 / 69
                    return np.where(robust, np.clip(err, -22, 22), err)

                u, w = residual(H, A, x, v), residual(A, H, z, -v)
                for s, j, b, c, sign in [(H, u, x, z, 1), (A, w, z, x, -1)]:
                    gain = np.maximum(floor, 1 / (k + s[3]))
                    s[0] += gain * j
                    s[1] -= gain * (w if sign == 1 else u)
                    s[2] += sign * delta
                    s[3] += 1
                    s[4] += b - c
                    s[5] += int(b > c)
                    s[6] += p * 40 / (40 + 5 * ot) - 69
                    s[7] += sign * f
                    s[8] = now
                    s[9] += int(b < c)
            if observe and y >= observe_from:
                observe(y, day, batch, state, True)
        prior = state
        print(y, len(teams), len(info), sum(r[-1] for r in info), flush=True)
        yield teams, state, info, np.array(X)


if __name__ == "__main__":
    for t, s, info, X in replay():
        y = info[0][0]
        np.save(f"cache/{y}", X)
        Path(f"cache/{y}.json").write_text(json.dumps(info))
