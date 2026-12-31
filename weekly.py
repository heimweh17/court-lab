"""Weekly challenger. Inputs through Sunday ET. No changes to published odds."""

import hashlib
import json
from ledger_keys import key_for, eligible_record
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from scipy.special import expit

from paired import paired
from study import metrics

ET = ZoneInfo("America/New_York")
ROOT = Path("analysis/weekly")


def cutoff(today):
    return str(today - timedelta(days=today.weekday() + 1))


def eligible(games, end):
    incomplete = [g[1] for g in games if g[0] <= end and g[5] is None]
    if incomplete:
        print("::warning::Weekly fit deferred pending results", incomplete[:10])
        return False
    return True


def due(games, today):
    end = cutoff(today)
    return not (ROOT / (end + ".json")).exists() and eligible(games, end)


def fit(X, y, penalty):
    scale = X.std(axis=0)
    scale[scale < 1e-7] = 1
    Z = X / scale
    beta = np.zeros(Z.shape[1])
    for _ in range(25):
        p = expit(Z @ beta)
        h = Z.T @ ((p * (1 - p))[:, None] * Z) + penalty * np.eye(len(beta))
        step = np.linalg.solve(h, Z.T @ (y - p) - penalty * beta)
        beta += step
        if abs(step).max() < 1e-8:
            break
    assert np.isfinite(beta).all() and abs(step).max() < 1e-6
    return (beta / scale).tolist()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(games):
    path = ROOT / "forecasts.json"
    if not path.exists():
        return
    saved = json.loads(path.read_text())
    done = []
    for day, i, h, a, v, x, z, p, stamp, _ in games:
        key = key_for(day, i, h, a, v, p, stamp)
        r = saved.get(key)
        if (
            r
            and x is not None
            and stamp == r["lock"]
            and eligible_record(key, day, r["at"])
        ):
            assert (
                r["official"] == p
                and datetime.fromisoformat(r["at"]).astimezone(ET).date().isoformat()
                < day
            )
            done.append((day, x > z, p, r["weekly"]))
    if done:
        days, y, b, q = map(np.array, zip(*done))
        result = {
            "through": max(days),
            "official": metrics(y, b),
            "weekly": metrics(y, q),
            "delta": paired(y, b, q, days),
        }
        (ROOT / "results.json").write_text(json.dumps(result, indent=2) + "\n")


def update(data, games):
    now = datetime.now(UTC)
    today = now.astimezone(ET).date()
    end = cutoff(today)
    ROOT.mkdir(exist_ok=True)
    path = ROOT / (end + ".json")
    years, dates, ids, scores, designs, *_ = data
    current = years == 2027
    assert np.array_equal(ids[current], [g[1] for g in games])
    if not path.exists():
        if not eligible(games, end):
            return
        mask = dates <= end
        assert np.isfinite(scores[mask]).all() and mask.sum() > 60000
        y = scores[mask, 0] > scores[mask, 1]
        models = {
            k: fit(designs[k][mask], y, c)
            for k, c in [("interactions", 200), ("shooting", 1)]
        }
        files = [
            *Path("cache").glob("*2027.parquet"),
            *Path("cache/pbp").glob("*2027.parquet"),
            Path("site/2027.json"),
            Path("analysis/research-inputs.json"),
        ]
        record = {
            "cutoff": end,
            "at": now.isoformat(),
            "lastGame": max(dates[mask]),
            "training": int(mask.sum()),
            "weights": models,
            "sha256": {p.as_posix(): digest(p) for p in files},
        }
        path.write_text(json.dumps(record, allow_nan=False, indent=2) + "\n")
        Path("cache/weekly-ready").write_text(end)
    models = json.loads(path.read_text())["weights"]
    probs = np.mean([expit(designs[k][current] @ w) for k, w in models.items()], axis=0)
    dest = ROOT / "forecasts.json"
    saved = json.loads(dest.read_text()) if dest.exists() else {}
    for j, (day, i, h, a, v, x, z, p, stamp, _) in enumerate(games):
        if not stamp or x is not None or day <= str(today):
            continue
        key = key_for(day, i, h, a, v, p, stamp)
        assert 0 < probs[j] < 1
        saved.setdefault(
            key,
            {
                "at": now.isoformat(timespec="seconds"),
                "cutoff": end,
                "lock": stamp,
                "official": p,
                "weekly": round(float(probs[j]), 6),
            },
        )
    dest.write_text(json.dumps(saved, indent=2, allow_nan=False) + "\n")
    print(end, len(saved), "prospective records")
