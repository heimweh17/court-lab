from model import *
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def save(name, data):
    Path("site/" + name + ".json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False)
    )


def forecast(prior, p, x, h, a, v, day, today, now):
    stamp = None
    if (
        prior
        and prior[2:5] == [h, a, v]
        and prior[0] == day
        and (prior[8] or prior[5] != None)
    ):
        p, stamp = prior[7:9]
    elif x == None:
        days = (date.fromisoformat(day) - today).days
        if 0 < days <= 3:
            stamp = now.isoformat(timespec="seconds")
        if days <= 0:
            p = None
    return p, stamp


def publish():
    config = json.loads(Path("production.json").read_text())
    idx = config["rating"]
    now = datetime.now(timezone.utc)
    today = now.astimezone(ZoneInfo("America/New_York")).date()
    old = Path("site/2027.json")
    prev = json.loads(old.read_text()) if old.exists() else {"games": []}
    before = {r[1]: r for r in prev["games"]}
    for teams, state, info, X in replay():
        y = info[0][0]
        if y < 2026:
            continue
        if y == 2026 and old.exists():
            continue
        prob = (
            json.loads(Path("cache/test.json").read_text())
            if y == 2026
            else expit(X[:, config["cols"]] @ config["weights"])
        )
        assert len(prob) == len(info)
        data = {}
        for t, meta in teams.items():
            o, d, e, n, m, w, pace, fac, _, l = state[t]
            data[t] = meta + [
                round(104 + o[idx], 2),
                round(104 - d[idx], 2),
                w,
                l,
                round(69 + pace / max(n, 1), 1),
                round(o[idx] + d[idx], 2),
            ]
        records = []
        for (_, day, i, h, a, v, x, z, ok), p in zip(info, prob):
            p, stamp = forecast(before.get(i), p, x, h, a, v, day, today, now)
            records.append(
                [
                    day,
                    i,
                    h,
                    a,
                    v,
                    x,
                    z,
                    round(float(p), 6) if p != None else None,
                    stamp,
                    ok,
                ]
            )
        if y == 2027:
            assert len(data) >= 350 and len(records) >= 5000
            assert {r[1] for r in before.values() if r[5] != None} <= {
                r[1] for r in records if r[5] != None
            }
            assert sum(r[-1] for r in records) > 0.97 * sum(
                r[5] != None for r in records
            )
        save(
            str(y),
            dict(
                teams=data,
                games=records,
                through=max(r[0] for r in records if r[5] != None),
                weights=config["weights"],
            ),
        )


if __name__ == "__main__":
    publish()
