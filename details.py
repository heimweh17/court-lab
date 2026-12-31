"""Build season supplements using the same daily state as the production model."""

from collections import defaultdict
from datetime import date
import json
import re
import sys
from pathlib import Path
import pyarrow.parquet as pq
from model import replay
from fetch import fetch
from publish import load_archive, lock_day, save


def rows(name, y, fields):
    tab = pq.read_table(f"cache/{name}_{y}.parquet", columns=fields.split())
    return zip(*(c.to_pylist() for c in tab.columns))


def splits(raw, n, total):
    scores = [int(s) for s in re.findall(r"'value':\s*(\d+)", raw or "")]
    return scores if n and len(scores) == n and n >= 2 and sum(scores) == total else []


def clean(x):
    return (x or "").replace("\ufffd", "'").strip()


def number(x):
    return int(float(x)) if x is not None and x != "" else None


def results_by_team(games):
    log = defaultdict(list)
    for day, _, h, a, _, x, z, *_ in games:
        if x is not None:
            log[h].append((day, int(x > z)))
            log[a].append((day, int(z > x)))
    return log


def with_form(side, log, day, stamp):
    # A prior 7th field, including an explicit null, is part of the snapshot.
    if len(side) > 6:
        return side
    wins, losses = side[3:5]
    n = wins + losses
    games = log[:n]
    valid = (
        len(games) == n
        and sum(w for _, w in games) == wins
        and all(d < day and (not stamp or d <= lock_day(stamp)) for d, _ in games)
    )
    recent = games[-5:]
    won = sum(w for _, w in recent)
    return [*side, [won, len(recent) - won] if valid and recent else None]


def frozen(prev, key, final, versions):
    _, h, a, v, stamp = key
    if prev and len(prev) == 13 and prev[-1][1:] == key[1:]:
        if stamp or (final and prev[11] and prev[-1] == key):
            return prev[9:11]
    if stamp:
        for entry in reversed(versions):
            game = entry["game"]
            if game[2:5] == [h, a, v] and game[8] == stamp and "snapshot" in entry:
                return [entry["snapshot"], entry["points"]]
    return None


def build(y, games, weeks, snap, archive):
    fetch((y, ("player_boxscores", "player_box")))
    path = Path(f"site/details-{y}.json")
    old = json.loads(path.read_text())["games"] if path.exists() else {}
    meta = {}
    for i, time, valid, tv, place, city, st, title, attendance, n, h, a in rows(
        "mbb_schedule",
        y,
        "game_id game_date_time time_valid broadcast_name venue_full_name venue_address_city venue_address_state notes_headline attendance status_period home_linescores away_linescores",
    ):
        meta[i] = [
            time.isoformat() if time and valid else None,
            clean(tv),
            clean(place),
            ", ".join(filter(None, [clean(city), clean(st)])),
            clean(title),
            number(attendance),
            n,
            h,
            a,
        ]
    box = {}
    for i, t, score, *stats in rows(
        "team_box",
        y,
        "game_id team_id team_score field_goals_made field_goals_attempted three_point_field_goals_made three_point_field_goals_attempted free_throws_made free_throws_attempted total_rebounds offensive_rebounds assists total_turnovers steals blocks fouls points_in_paint fast_break_points largest_lead",
    ):
        b = list(map(number, stats))
        if (
            None not in b[:6]
            and 2 * b[0] + b[2] + b[4] == number(score)
            and all(0 <= b[j] <= b[j + 1] for j in (0, 2, 4))
        ):
            box[i, t, number(score)] = b
    players = defaultdict(list)
    for i, t, name, m, p, r, a in rows(
        "player_box",
        y,
        "game_id team_id athlete_display_name minutes points rebounds assists",
    ):
        if name and m and number(m) > 0 and None not in (p, r, a):
            players[i, t].append([clean(name), number(p), number(r), number(a)])

    def leaders(i, t, x):
        group = players[i, t]
        if group and sum(p[1] for p in group) == x:
            return sorted(group, key=lambda p: (p[1], p[2], p[3]), reverse=True)[:3]
        return []

    base, off, defense, court, tempo = json.loads(Path("site/points.json").read_text())[
        "weights"
    ]
    out = {}
    log = results_by_team(games)
    locks = load_archive() if y == 2027 else {}
    for d, i, h, a, v, x, z, p, lock, ok in games:
        *details, n, hs, az = meta[i]
        periods = [splits(hs, n, x), splits(az, n, z)]
        before = snap[i]
        key = [d, h, a, v, lock]
        prev = old.get(str(i))
        cached = frozen(prev, key, x is not None, locks.get(str(i), []))
        if cached:
            before, prediction = cached
        else:
            H, A = before
            total = base + tempo * (H[5] + A[5] - 138)
            prediction = [
                round(
                    total + off * (s[1] - 104) + defense * (r[2] - 104) + court * edge,
                    2,
                )
                for s, r, edge in [(A, H, -v), (H, A, v)]
            ]
        before = [with_form(side, log[t], d, lock) for side, t in zip(before, (h, a))]
        out[i] = [
            *details,
            periods if all(periods) else [],
            [box.get((i, h, x)), box.get((i, a, z))],
            [leaders(i, h, x), leaders(i, a, z)],
            before,
            prediction,
            x is not None,
            key,
        ]
    finals = sum(g[5] != None for g in games)
    print(
        y,
        finals,
        [
            sum(bool(r[j]) if j == 6 else all(r[j]) for r in out.values())
            for j in (6, 7, 8)
        ],
    )
    assert sum(all(r[7]) for r in out.values()) > 0.94 * finals
    save(f"details-{y}", dict(games=out, weeks=list(weeks.values()), history=archive))


def run():
    config = json.loads(Path("production.json").read_text())
    idx = config["rating"]
    weeks, snap = {}, {}

    def observe(y, day, batch, state, post):
        if y not in years or post and all(g[5] is None for g in batch):
            return
        order = sorted(
            sorted(state), key=lambda t: -round(state[t][0][idx] + state[t][1][idx], 2)
        )
        if post:
            weeks[date.fromisoformat(day).isocalendar()[:2]] = [day, order]
            return
        ranks = {t: i + 1 for i, t in enumerate(order)}

        def side(t):
            o, d, _, n, _, w, pace, _, _, l = state[t]
            return [
                ranks[t],
                round(104 + o[idx], 2),
                round(104 - d[idx], 2),
                w,
                l,
                round(69 + pace / (n + 5), 2),
            ]

        for _, i, h, a, *_ in batch:
            snap[i] = [side(h), side(a)]

    archive = []
    years = set(map(int, sys.argv[1:])) or {2026, 2027}
    for _, _, info, _ in replay(observe=observe):
        y = info[0][0]
        if y in years:
            data = json.loads(Path(f"site/{y}.json").read_text())
            build(y, data["games"], weeks, snap, archive)
        if y >= 2022:
            archive.extend([y, *g[1:8]] for g in info if g[6] != None)
        weeks.clear()
        snap.clear()


if __name__ == "__main__":
    run()
