from model import *
from datetime import datetime, timezone
from zoneinfo import ZoneInfo


def save(name, data):
    Path("site/" + name + ".json").write_text(
        json.dumps(data, separators=(",", ":"), allow_nan=False)
    )


ET = ZoneInfo("America/New_York")
ARCHIVE = Path("site/lock-archive.json")


def lock_day(stamp):
    dt = datetime.fromisoformat(stamp)
    if dt.tzinfo is None:
        raise ValueError("Forecast timestamp must include a time zone")
    return dt.astimezone(ET).date().isoformat()


def usable_lock(row, h, a, v, day):
    # Same-day locks are never issued. A game moved earlier must still pass
    # this check even when the upstream time or venue timezone is uncertain.
    return bool(
        row
        and row[8]
        and row[7] is not None
        and row[2:5] == [h, a, v]
        and lock_day(row[8]) < min(day, row[0])
    )


def load_archive():
    return json.loads(ARCHIVE.read_text()) if ARCHIVE.exists() else {}


def previous(row, versions, h, a, v, day):
    if usable_lock(row, h, a, v, day):
        return row
    for entry in reversed(versions):
        if usable_lock(entry["game"], h, a, v, day):
            return entry["game"]
    return row


def archive_changes(history, before, records, details):
    """Keep every superseded dated version, including an exact frozen snapshot."""
    active = {r[1]: r for r in records}
    for i, row in before.items():
        if not row[8]:
            continue
        current = active.get(i)
        if current and row[:5] == current[:5] and row[7:9] == current[7:9]:
            continue
        item = {"game": row}
        prev = details.get(str(i))
        if prev and prev[-1] == [row[0], *row[2:5], row[8]]:
            item["snapshot"], item["points"] = prev[9:11]
        versions = history.setdefault(str(i), [])
        if not any(v["game"] == row for v in versions):
            versions.append(item)
    return history


def forecast(prior, p, x, h, a, v, day, today, now):
    stamp = None
    if usable_lock(prior, h, a, v, day):
        return tuple(prior[7:9])
    if (
        prior
        and prior[2:5] == [h, a, v]
        and prior[0] == day
        and not prior[8]
        and prior[5] is not None
        and x is not None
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
    history = load_archive()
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
            prior = (
                previous(before.get(i), history.get(str(i), []), h, a, v, day)
                if y == 2027
                else None
            )
            p, stamp = forecast(prior, p, x, h, a, v, day, today, now)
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
            detail_path = Path("site/details-2027.json")
            details = (
                json.loads(detail_path.read_text())["games"]
                if detail_path.exists()
                else {}
            )
            archive_changes(history, before, records, details)
            assert len(data) >= 350 and len(records) >= 5000
            assert {r[1] for r in before.values() if r[5] != None} <= {
                r[1] for r in records if r[5] != None
            }
            assert sum(r[-1] for r in records) > 0.97 * sum(
                r[5] != None for r in records
            )
            save("lock-archive", history)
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
