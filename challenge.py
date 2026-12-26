"""Expanding-window model search and a single frozen forward check."""

import json
from pathlib import Path

import numpy as np
from scipy.special import expit, ndtr
from sklearn.ensemble import HistGradientBoostingRegressor

from rotation_study import design
from study import calibrate, load, metrics


def inputs():
    x, r = load(2027)
    yr = np.array([g[0] for g in r])
    days = np.array([g[1] for g in r])
    ids = np.array([g[2] for g in r])
    scores = np.array([g[6:8] for g in r], float)
    s = np.load("cache/scoring.npy")
    c = np.load("cache/context.npz")
    assert np.array_equal(s[:, 0], ids) and np.array_equal(c["ids"], ids)
    m = np.load("cache/minutes.npz")
    n, p = m["n"], m["p"]
    pbp = np.load("cache/pbp.npy")
    geo = c["geo"]
    ridge = c["ratings"][:, :9]
    total = c["ratings"][:, 9:]
    rot = design(x, p, n)["Timing + Box + Ensemble + Decay 24"]
    core = x[:, [0, 65]]
    early = np.exp(-n[:, None] / 9)
    mix = np.c_[
        ridge * early,
        p * early,
        p * ridge[:, 3:4],
        x[:, 65] * np.abs(x[:, 65]),
        x[:, 65] * s[:, 5],
        x[:, 0] * x[:, 65] ** 2,
    ]
    sets = {
        "current": core,
        "rotation": rot,
        "travel": np.c_[rot, geo],
        "play": np.c_[rot, pbp],
        "ridge": np.c_[rot, ridge],
        "combined": np.c_[rot, geo, ridge],
        "shooting": np.c_[rot, geo, ridge, pbp],
        "interactions": np.c_[rot, geo, ridge, pbp, mix],
        "compact": np.c_[
            core, ridge[:, 3:6], geo[:, [1, 5, 8, 10]], p * early, pbp[:, [0, 1, 2, 11]]
        ],
        "noPlayers": np.c_[rot[:, :-7], geo, ridge, pbp],
    }
    sums = np.c_[np.ones(len(r)), s[:, 1] + s[:, 3], s[:, 2] + s[:, 4], s[:, 5]]
    calendar = np.c_[
        n, np.exp(-n / 8), x[:, 0], np.abs(x[:, 65]), sums[:, 1:3] ** 2, s[:, 6:]
    ]
    totals = {
        "simple": sums,
        "ridge": np.c_[sums, total],
        "calendar": np.c_[sums, calendar],
        "full": np.c_[sums, calendar, total],
        "style": np.c_[sums, calendar, total, abs(pbp), abs(geo)],
    }
    return yr, days, ids, scores, sets, totals, s


def predict(Z, tr, te, target, penalty, logistic=False, weights=None):
    X = Z[tr]
    scale = X.std(0)
    scale[scale < 1e-7] = 1
    X = X / scale
    y = target[tr]
    wt = np.ones(len(X)) if weights is None else weights[tr]
    prior = penalty * np.eye(X.shape[1])
    b = np.zeros(X.shape[1])
    if logistic:
        for _ in range(10):
            p = expit(X @ b)
            v = p * (1 - p) * wt
            h = X.T @ (v[:, None] * X) + prior
            step = np.linalg.solve(h, X.T @ ((y - p) * wt) - prior @ b)
            b += step
            if abs(step).max() < 1e-7:
                break
    else:
        b = np.linalg.solve(X.T @ (X * wt[:, None]) + prior, X.T @ (y * wt))
    return Z[te] @ (b / scale)


def trials(data, year, keep=None):
    yr, _days, _ids, scores, sets, totals, s = data
    tr = yr < year
    te = yr == year
    gap = scores[:, 0] - scores[:, 1]
    win = (gap > 0).astype(float)
    assert np.isfinite(gap[tr]).all()
    probs = {}
    margins = {}
    points = {}

    def want(key):
        return keep is None or key in keep

    for family, Z in sets.items():
        if family == "current":
            b, c = calibrate(Z[tr], win[tr])
            probs["current"] = expit(Z[te] @ np.array([b.item(), c.item()]))
            continue
        for penalty in [1, 20, 200, 1500]:
            for years in (
                [0, 3]
                if family in ("rotation", "combined", "shooting", "interactions")
                else [0]
            ):
                name = f"{family}/{penalty}/{years}"
                wt = 2.0 ** ((yr - year + 1) / years) if years else None
                if want(name):
                    probs[name] = expit(predict(Z, tr, te, win, penalty, True, wt))
                key = "gap/" + name
                if keep and not any(k.startswith(key + "#") or k == key for k in keep):
                    continue
                g = predict(Z, tr, te, gap, penalty, False, wt)
                margins[key] = g
                for spread in [10.5, 11.5, 12.5]:
                    probs[key + "#" + str(spread)] = ndtr(g / spread)
                probs[key + "#logit"] = expit(g / 6.7)
    for family, Z in totals.items():
        for penalty in [1, 100, 1000]:
            key = f"total/{family}/{penalty}"
            if want(key):
                points[key] = predict(Z, tr, te, scores.sum(1), penalty)
    if want("trees"):
        model = HistGradientBoostingRegressor(
            max_leaf_nodes=7,
            min_samples_leaf=100,
            learning_rate=0.07,
            max_iter=100,
            early_stopping=False,
            random_state=42,
        )
        model.fit(totals["full"][tr], scores[tr].sum(1))
        points["trees"] = model.predict(totals["full"][te])
    # Reproduce the current per-side linear fit exactly.
    v = sets["current"][:, 0]
    H = np.c_[np.ones(len(s)), s[:, 1:3], v, s[:, 5]]
    A = np.c_[np.ones(len(s)), s[:, 3:5], -v, s[:, 5]]
    b = np.linalg.lstsq(np.vstack([H[tr], A[tr]]), scores[tr].T.ravel(), rcond=None)[0]
    margins["current"] = (H[te] - A[te]) @ b
    points["current"] = (H[te] + A[te]) @ b
    return probs, margins, points


def mae(y, p):
    return round(float(np.mean(abs(y - p))), 6)


def select(d):
    yr, _, _, scores, *_ = d
    fields = []
    for year in range(2019, 2026):
        print(year, flush=True)
        fields.append(trials(d, year))
    P, G, T = [
        {k: np.concatenate([part[j][k] for part in fields]) for k in fields[0][j]}
        for j in range(3)
    ]
    mask = (yr >= 2019) & (yr <= 2025)
    out = scores[mask]
    gap = out[:, 0] - out[:, 1]
    y = gap > 0
    val = {k: metrics(y, p) for k, p in P.items()}
    print(val["rotation/1/0"], val["current"], flush=True)
    assert val["rotation/1/0"] == [37562, 0.531027, 0.179459, 0.7256]
    assert val["current"] == [37562, 0.535454, 0.181218, 0.720595]
    # Blend one representative of each distinct feature family.
    pool = {}
    for key in sorted(val, key=lambda k: val[k][1]):
        pool.setdefault(key.removeprefix("gap/").split("/")[0], key)
    ensembles = {}
    for size in (2, 3, 5, 8):
        members = list(pool.values())[:size]
        name = "blend" + str(size)
        ensembles[name] = members
        P[name] = np.mean([P[k] for k in members], 0)
        val[name] = metrics(y, P[name])
    best = min(val, key=lambda k: val[k][1])
    margins = {k: mae(gap, p) for k, p in G.items()}
    totals = {k: mae(out.sum(1), p) for k, p in T.items()}
    g = min(margins, key=margins.get)
    t = min(totals, key=totals.get)
    order = lambda a: dict(
        sorted(a.items(), key=lambda z: z[1][1] if type(z[1]) == list else z[1])
    )
    picks = {"win": ensembles.get(best, [best]), "margin": g, "total": t}
    report = {
        "selected": picks,
        "best": best,
        "alternatives": ensembles,
        "probability": order(val),
        "margin": order(margins),
        "total": order(totals),
    }
    Path("analysis/challenge.json").write_text(json.dumps(report, indent=2))
    print(picks, best, val[best], g, margins[g], t, totals[t])
    np.savez(
        "cache/development.npz",
        base=P["current"],
        rotation=P["rotation/1/0"],
        p=P[best],
        oldT=T["current"],
        newT=T[t],
        oldG=G["current"],
        newG=G[g],
    )


if __name__ == "__main__":
    select(inputs())
