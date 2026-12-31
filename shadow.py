"""Prospective research ledger. Never edits production forecasts or re-selects models."""

import hashlib
import json
from ledger_keys import key_for, eligible_record
import sys
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from verify import inventory, verify


def read(path):
    return json.loads(Path(path).read_text())


def main():
    published = read("site/2027.json")
    ledger = read("analysis/shadow.json")
    weekly_path = Path("analysis/weekly/forecasts.json")
    challenger = read(weekly_path) if weekly_path.exists() else {}
    shift = read("analysis/shift-shadow.json")
    pending = False
    results = []
    today = datetime.now(ZoneInfo("America/New_York")).date()
    for day, i, h, a, v, x, z, p, stamp, _ in published["games"]:
        if not stamp:
            continue
        key = key_for(day, i, h, a, v, p, stamp)
        saved = ledger["records"].get(key)
        if x is None and date.fromisoformat(day) > today:
            pending |= not saved or key not in challenger or key not in shift
        if saved and x is not None and eligible_record(key, day, saved["asof"]):
            assert saved["production"] == p
            assert datetime.fromisoformat(saved["asof"]).astimezone(
                ZoneInfo("America/New_York")
            ).date() < date.fromisoformat(day)
            results.append((day, x, z, saved))
    if results:
        import numpy as np

        from paired import paired
        from study import metrics

        days, x, z, records = zip(*results)
        y = np.array(x) > np.array(z)
        probs = {
            k: np.array([r[k] for r in records])
            for k in ("production", "rotation", "candidate")
        }
        report = {k: metrics(y, q) for k, q in probs.items()}
        report["delta"] = paired(y, probs["production"], probs["candidate"], days)
        report["through"] = max(days)
        Path("analysis/live.json").write_text(json.dumps(report, indent=2) + "\n")
    from shift_track import evaluate

    evaluate(published["games"])
    import weekly

    weekly.evaluate(published["games"])
    pending |= weekly.due(published["games"], today)
    if not pending and "--rebuild" not in sys.argv:
        print("No new pregame locks.")
        return
    if inventory() != read("site/sources.json"):
        raise RuntimeError("The schedule or team boxes do not match the published run.")
    import numpy as np

    from challenge import inputs
    from context_features import places, ratings, schedule
    from forward_check import forecast, lock
    from possessions import build
    from prepare_trials import prepare
    from study import load

    prepare()
    _, games = load(2027)
    np.savez(
        "cache/context.npz",
        geo=schedule(games, places()),
        ratings=ratings(games),
        ids=[g[2] for g in games],
    )
    build()
    frozen = read("analysis/research-inputs.json")
    verify(
        {
            k: hashlib.sha256((Path("cache") / k).read_bytes()).hexdigest()
            for k in frozen
            if "2027" not in k
        },
        frozen,
    )
    d = inputs()
    lock(d, forecast(d, 2027, ledger["model"]), ledger["model"])
    from shift_track import update

    update(games)
    weekly.update(d, published["games"])


if __name__ == "__main__":
    main()
