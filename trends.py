"""Compare prespecified validation leaders on identical dates."""

from study import *

x, rows = load(2026)
train = np.array([r[0] < 2026 for r in rows])
target = np.array([r[6] > r[7] for r in rows])
days = np.array([r[1] for r in rows])[~train]
_, groups = np.unique(days, return_inverse=True)
n = np.bincount(groups)
rng = np.random.default_rng(20261225)
boots = rng.integers(0, len(n), (5000, len(n)))
b, c = calibrate(x[train], target[train])


def loss(name):
    j = sets[name][1]
    logit = x[~train, 0] * b[j - 1] + x[~train, j] * c[j - 1]
    return np.logaddexp(0, logit) - target[~train] * logit


s = json.loads(Path("analysis/selection.json").read_text())
best = loss(s["winner"])
report = {}
for prefix in ["points/", "Elo/", "robust/"]:
    name = next(k for k in s["validation"] if k.startswith(prefix))
    diff = best - loss(name)
    means = np.bincount(groups, weights=diff)[boots].sum(1) / n[boots].sum(1)
    report[name] = [float(diff.mean()), *np.quantile(means, [0.025, 0.975]).tolist()]
print(report)
Path("analysis/paired.json").write_text(json.dumps(report, indent=2))
for j in range(5):
    for v in sorted(set(row[j] for row in grid)):
        scores = [s["validation"]["/".join(map(str, g))][1] for g in grid if g[j] == v]
        print(j, v, round(np.mean(scores), 6))
