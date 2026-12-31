"""Score the frozen choice on later games and save a prospective forecast ledger."""

import json
from ledger_keys import key_for
from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from challenge import inputs, mae, metrics, trials
from paired import paired


def score(actual, days, base, rotation, p, oldT, newT, oldG, newG):
    y = actual[:, 0] > actual[:, 1]
    summary = {
        k: metrics(y, q)
        for k, q in [("current", base), ("rotation", rotation), ("candidate", p)]
    }
    for label, q in [("production", base), ("previous", rotation)]:
        result = paired(y, q, p, days)
        assert abs(result[0] - (summary["candidate"][1] - metrics(y, q)[1])) < 1.1e-6
        summary[label + "_delta"] = np.round(result, 6).tolist()
    for label, t, g in [("old", oldT, oldG), ("new", newT, newG)]:
        summary[label + "_error"] = [
            mae(actual[:, 0] - actual[:, 1], g),
            mae(actual.sum(1), t),
            mae(actual, np.c_[t + g, t - g] / 2),
        ]
    return summary


def forecast(d, year, choice):
    win = choice["win"]
    P, G, T = trials(
        d,
        year,
        set(win + ["current", "rotation/1/0", choice["margin"], choice["total"]]),
    )
    return {
        "base": P["current"],
        "rotation": P["rotation/1/0"],
        "p": np.mean([P[k] for k in win], 0),
        "oldT": T["current"],
        "newT": T[choice["total"]],
        "oldG": G["current"],
        "newG": G[choice["margin"]],
    }


def lock(d, forecast, choice):
    yr, _days, ids, _scores, *_ = d
    path = Path("analysis/shadow.json")
    existing = (
        json.loads(path.read_text())
        if path.exists()
        else {"model": choice, "records": {}}
    )
    assert existing["model"] == choice
    published = json.loads(Path("site/2027.json").read_text())
    now = datetime.now(UTC)
    today = now.astimezone(ZoneInfo("America/New_York")).date()
    order = ids[yr == 2027]
    assert np.array_equal(order, [g[1] for g in published["games"]])
    assert all(np.isfinite(values).all() for values in forecast.values())
    for j, (day, i, h, a, v, x, z, q, stamp, ok) in enumerate(published["games"]):
        if not stamp or q is None or x is not None or date.fromisoformat(day) <= today:
            continue
        key = key_for(day, i, h, a, v, q, stamp)
        if key in existing["records"]:
            continue
        if not (0 <= forecast["p"][j] <= 1):
            raise ValueError("Invalid forecast")
        t, g = forecast["newT"][j], forecast["newG"][j]
        existing["records"][key] = {
            "asof": now.isoformat(timespec="seconds"),
            "through": published["through"],
            "production": q,
            "rotation": round(float(forecast["rotation"][j]), 6),
            "candidate": round(float(forecast["p"][j]), 6),
            "home": round(float((t + g) / 2), 2),
            "away": round(float((t - g) / 2), 2),
        }
    path.write_text(json.dumps(existing, indent=2, allow_nan=False) + "\n")
    print(len(existing["records"]), "locked in research ledger")


def run():
    d = inputs()
    yr, days, ids, scores, *_ = d
    choice = json.loads(Path("analysis/challenge.json").read_text())["selected"]
    report = {}
    dev = np.load("cache/development.npz")
    mask = (yr >= 2019) & (yr <= 2025)
    report["validation"] = score(scores[mask], days[mask], **dev)
    for year in range(2019, 2026):
        test = yr == year
        report[year] = score(
            scores[test], days[test], **{k: v[yr[mask] == year] for k, v in dev.items()}
        )
    for year in (2026, 2027):
        out = forecast(d, year, choice)
        take = yr == year
        valid = np.isfinite(scores[take, 0])
        base = np.array(
            [
                g[7]
                for g in json.loads(Path(f"site/{year}.json").read_text())["games"]
                if g[5] is not None
            ]
        )
        if year == 2026:
            np.testing.assert_allclose(base, out["base"][valid], atol=6e-7)
        report[year] = score(
            scores[take][valid],
            days[take][valid],
            **{k: v[valid] for k, v in out.items()},
        )
        np.savez(
            f"cache/held{year}.npz",
            ids=ids[take][valid],
            **{k: v[valid] for k, v in out.items()},
        )
    for k in ["validation", 2026, 2027]:
        print(k, report[k])
    Path("analysis/forward.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    lock(d, out, choice)


if __name__ == "__main__":
    run()
