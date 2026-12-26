from model import *
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits

threadpool_limits(1)


def load(end):
    data = []
    rows = []
    for i in range(2014, end + 1):
        data.append(np.load(f"cache/{i}.npy"))
        rows += json.loads(Path(f"cache/{i}.json").read_text())
    return np.vstack(data), rows


def metrics(y, p):
    p = np.clip(p, 1e-7, 1 - 1e-7)
    return [
        len(y),
        *np.round(
            [
                -np.mean(np.where(y, np.log(p), np.log1p(-p))),
                np.mean((y - p) ** 2),
                np.mean((p > 0.5) == y),
            ],
            6,
        ).tolist(),
    ]


# Fit home and strength coefficients for each rating in parallel.
def calibrate(x, y):
    v = x[:, 0, None]
    a = x[:, 1:119]
    b = np.zeros(a.shape[1])
    c = b.copy()
    for step in range(7):
        p = expit(v * b + a * c)
        w = p * (1 - p)
        r = y[:, None] - p
        hh = (w * v).sum(0) + 0.01
        ha = (w * v * a).sum(0)
        aa = (w * a * a).sum(0) + 0.01
        h = (r * v).sum(0)
        u = (r * a).sum(0)
        det = hh * aa - ha**2
        b += (h * aa - u * ha) / det
        c += (u * hh - h * ha) / det
    return b, c


# Index 118 raw, 119-123 factors, 124 rest, 125 pace, 126 venue progression
sets = {"Venue": [0], "Raw": [0, 118]}
for j, g in enumerate(grid):
    sets["/".join(map(str, g))] = [0, j + 1]
for j in range(9):
    sets[f"Elo/{K[j]}/{ret[j]}"] = [0, 109 + j]
blend = [0, 10, 22, 46, 58, 82, 94, 113, 116]
sets.update(
    {
        "Blend": blend,
        "Rest": blend + [124],
        "Box": blend + list(range(119, 124)),
        "Full": blend + list(range(118, 127)),
        "Trees": blend + list(range(118, 127)),
    }
)


def fit(x, y, cols):
    a = x[:, cols]
    scale = np.maximum(a.std(0), 0.001)
    m = LogisticRegression(max_iter=500, C=0.01, fit_intercept=False, tol=1e-8).fit(
        a / scale, y
    )
    return m.coef_[0] / scale


def run(end):
    x, rows = load(end)
    yr = np.array([r[0] for r in rows])
    y = np.array([r[6] > r[7] for r in rows])
    preds = {}
    for i in range(2019, end + 1):
        tr = yr < i
        te = yr == i
        a = x[tr]
        t = x[te]
        u = y[tr]
        b, c = calibrate(a, u)
        pred = expit(t[:, 0, None] * b + t[:, 1:119] * c)
        out = {}
        for name, cols in sets.items():
            if name == "Trees":
                m = HistGradientBoostingClassifier(
                    max_iter=85,
                    max_leaf_nodes=9,
                    l2_regularization=5,
                    early_stopping=False,
                    random_state=1,
                )
                f = a[:, cols]
                m.fit(np.vstack([f, -f]), np.r_[u, ~u])
                z = t[:, cols]
                p = (m.predict_proba(z)[:, 1] + m.predict_proba(-z)[:, 0]) / 2
            elif len(cols) == 2:
                p = pred[:, cols[1] - 1]
            else:
                p = expit(t[:, cols] @ fit(a, u, cols))
            out[name] = p
        preds[i] = out
        print(i, flush=True)
    dev = (yr >= 2019) & (yr <= 2025)
    table = {
        n: metrics(y[dev], np.concatenate([preds[i][n] for i in range(2019, 2026)]))
        for n in sets
    }
    order = sorted(table, key=lambda n: table[n][1])
    print([(n, table[n]) for n in order[:8]], flush=True)
    config = Path("analysis/selection.json")
    if end == 2025:
        config.write_text(
            json.dumps(
                dict(
                    winner=order[0],
                    ratings=min(
                        (n for n in sets if n.startswith(("eff", "robust"))),
                        key=lambda n: table[n][1],
                    ),
                    validation={n: table[n] for n in order},
                ),
                indent=2,
            )
        )
        return
    choice = json.loads(config.read_text())
    name = choice["winner"]
    assert name == order[0] and name != "Trees"
    p = preds[2026][name]
    z = y[yr == 2026]
    audit = dict(
        years={i: metrics(y[yr == i], preds[i][name]) for i in preds},
        test={n: metrics(z, preds[2026][n]) for n in order},
    )
    audit["bins"] = []
    for j in range(10):
        mask = (p >= j / 10) & (p < (j + 1) / 10)
        if mask.any():
            audit["bins"].append(
                [int(mask.sum()), float(p[mask].mean()), float(z[mask].mean())]
            )
    for label, mask in [
        ("neutral", x[yr == 2026, 0] == 0),
        ("opening", np.array([r[1][5:7] == "11" for r in rows if r[0] == 2026])),
    ]:
        audit[label] = metrics(z[mask], p[mask])
    Path("site/audit.json").write_text(json.dumps(audit, indent=2))
    print(audit["years"])
    cols = sets[name]
    Path("production.json").write_text(
        json.dumps(
            dict(
                name=name,
                cols=cols,
                weights=[float(w[cols[1] - 1]) for w in calibrate(x, y)]
                if len(cols) == 2
                else fit(x, y, cols).tolist(),
                rating=sets[choice["ratings"]][1] - 1,
            ),
            indent=2,
        )
    )
    Path("cache/test.json").write_text(json.dumps(p.tolist()))


if __name__ == "__main__":
    import sys

    run(int(sys.argv[1]))
