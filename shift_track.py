"""Generate prospective rotation-adjusted forecasts alongside the fixed blend."""

import json
from ledger_keys import key_for, eligible_record
from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit, logit

from form_study import features
from paired import paired
from study import metrics


def fit():
    c = np.load("cache/form-study.npz")
    yr, y = c["yr"], c["y"]
    X = c["1"][:, 2:6]
    tr = (yr >= 2016) & (yr <= 2026)
    scale = X[tr].std(0)
    Z = X[tr] / scale
    u = logit(c["b"][tr])
    w = 2.0 ** ((yr[tr] - 2026) / 3)

    def objective(b):
        t = u + Z @ b
        return w @ (np.logaddexp(0, t) - y[tr] * t) + 500 * (b @ b), Z.T @ (
            (expit(t) - y[tr]) * w
        ) + 1000 * b

    sol = minimize(objective, np.zeros(4), jac=True, method="BFGS")
    assert abs(sol.jac).max() < 1e-4
    Path("analysis/shift-weights.json").write_text(
        json.dumps((sol.x / scale).tolist()) + "\n"
    )


def update(games):
    path = Path("analysis/shift-shadow.json")
    saved = json.loads(path.read_text()) if path.exists() else {}
    original = json.loads(Path("analysis/shadow.json").read_text())["records"]
    weights = json.loads(Path("analysis/shift-weights.json").read_text())
    now = datetime.now(UTC)
    today = now.astimezone(ZoneInfo("America/New_York")).date()
    matches = {g[1]: g for g in json.loads(Path("site/2027.json").read_text())["games"]}
    season = [g for g in games if g[0] == 2027]
    values = features(season)[1][:, 2:6] @ weights
    through = max_day(season)
    for row, delta in zip(season, values):
        _, day, i, h, a, v, x, _z, _ = row
        key = key_for(day, i, h, a, v, *matches[i][7:9])
        if key not in original:
            continue
        base = original[key]["candidate"]
        if key in saved:
            assert saved[key]["blend"] == base

        elif (
            x is None
            and date.fromisoformat(day) > today
            and original[key]["through"] == through
        ):
            saved[key] = {
                "asof": now.isoformat(timespec="seconds"),
                "blend": base,
                "shift": round(float(expit(logit(base) + delta)), 6),
            }
    path.write_text(json.dumps(saved, indent=2, allow_nan=False) + "\n")


def evaluate(games):
    records = json.loads(Path("analysis/shift-shadow.json").read_text())
    results = []
    for day, i, h, a, v, x, z, *extra in games:
        if extra and not extra[1]:
            continue
        key = key_for(day, i, h, a, v, *(extra[:2] or [None, None]))
        item = records.get(key)
        if item and x is not None and eligible_record(key, day, item["asof"]):
            assert datetime.fromisoformat(item["asof"]).astimezone(
                ZoneInfo("America/New_York")
            ).date() < date.fromisoformat(day)
            results.append((day, x > z, item["blend"], item["shift"]))
    if results:
        days, y, b, p = map(np.array, zip(*results))
        report = {
            "blend": metrics(y, b),
            "shift": metrics(y, p),
            "delta": paired(y, b, p, days),
        }
        Path("analysis/shift-live.json").write_text(json.dumps(report, indent=2) + "\n")


def max_day(season):
    return max(g[1] for g in season if g[6] is not None)


if __name__ == "__main__":
    fit()
    update(json.loads(Path("cache/2027.json").read_text()))
