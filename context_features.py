"""Pregame geography, schedule load and joint opponent-adjusted team ratings."""

import hashlib
import math
import re
import zipfile
from collections import Counter, defaultdict
from datetime import date
from itertools import groupby
from pathlib import Path

import numpy as np
import requests
from scipy.linalg import solve

from details import rows
from study import load

URL = "https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2013_Gazetteer/2013_Gaz_place_national.zip"


def normalize(city):
    return re.sub("[^a-z]", "", (city or "").lower().replace("saint ", "st "))


def places():
    path = Path("cache/places.zip")
    if not path.exists():
        response = requests.get(URL, timeout=60)
        response.raise_for_status()
        path.write_bytes(response.content)
    print("Gazetteer", hashlib.sha256(path.read_bytes()).hexdigest())
    with zipfile.ZipFile(path) as z:
        lookup = {}
        for line in z.read(z.namelist()[0]).decode("latin1").splitlines()[1:]:
            parts = line.split("\t")
            city = re.sub(
                r" (city|town|village|CDP|borough|municipality|urban county|unified government)( .*)?$",
                "",
                parts[3],
            )
            key = parts[0], normalize(city)
            lookup[key] = tuple(map(float, parts[-2:])) if key not in lookup else None
    return lookup


def distance(a, b):
    lat, lon = map(math.radians, a)
    x, y = map(math.radians, b)
    return 12742 * math.asin(
        min(
            1,
            math.hypot(
                math.sin((lat - x) / 2),
                math.sqrt(math.cos(lat) * math.cos(x)) * math.sin((lon - y) / 2),
            ),
        )
    )


def schedule(games, lookup):
    homes = defaultdict(Counter)
    geo = []
    for y, season in groupby(games, key=lambda r: r[0]):
        venues = {
            i: (lookup.get((state, normalize(city))), conf)
            for i, city, state, conf in rows(
                "mbb_schedule",
                y,
                "game_id venue_address_city venue_address_state conference_competition",
            )
        }
        played = defaultdict(list)
        for day, daily in groupby(season, key=lambda r: r[1]):
            batch = list(daily)
            today = date.fromisoformat(day).toordinal()
            for _, _, i, h, a, v, x, z, _ in batch:
                venue, conf = venues[i]

                def home(t):
                    return homes[t].most_common(1)[0][0] if homes[t] else None

                def last(t, played=played, today=today):
                    return (
                        played[t][-1][1]
                        if played[t] and today - played[t][-1][0] <= 3
                        else home(t)
                    )

                def load7(t, played=played, today=today):
                    return sum(today - d <= 7 for d, _ in played[t])

                def rest(t, played=played, today=today):
                    return min(10, today - played[t][-1][0]) if played[t] else 10

                def travel(f, venue=venue, h=h, a=a):
                    if not (venue and f(h) and f(a)):
                        return [0] * 4
                    dh, da = [distance(f(t), venue) for t in (h, a)]
                    return [
                        (da - dh) / 1000,
                        math.log((da + 50) / (dh + 50)),
                        int(dh < 100) - int(da < 100),
                        abs(venue[1] - f(a)[1]) - abs(venue[1] - f(h)[1]),
                    ]

                geo.append(
                    [
                        *travel(home),
                        *travel(last),
                        load7(h) - load7(a),
                        rest(h) - rest(a),
                        int(rest(h) == 1) - int(rest(a) == 1),
                        v * int(bool(conf)),
                    ]
                )
            for _, _, i, h, a, v, x, z, _ in batch:
                if x is None:
                    continue
                venue = venues[i][0]
                for t in (h, a):
                    played[t].append((today, venue))
                if v and venue:
                    homes[h][venue] += 1
        for t, c in homes.items():
            if c:
                homes[t] = Counter({c.most_common(1)[0][0]: 2})
    return np.asarray(geo)


def ratings(games):
    # A separate least-squares fit for margins and totals; prior seasons shrink to zero.
    prior = {}
    outputs = []
    for y, season in groupby(games, key=lambda r: r[0]):
        season = list(season)
        ids = sorted({t for g in season for t in g[3:5]})
        idx = {t: j for j, t in enumerate(ids)}
        n = len(ids)
        K = np.array([3.0, 9.0, 18.0])
        penalty = K[:, None, None] * np.eye(n)
        graph = np.zeros((n, n))
        rhs = np.zeros((n, 3))
        pace_rhs = np.zeros((n, 3))
        start = np.array([prior.get(t, np.zeros((3, 6))) for t in ids]).transpose(
            1, 0, 2
        )
        dirty = True
        for day, daily in groupby(season, key=lambda r: r[1]):
            batch = list(daily)
            if dirty:
                summ = 2 * np.diag(graph.diagonal()) - graph
                fit = []
                for j, k in enumerate(K):
                    strength = solve(
                        graph + penalty[j],
                        rhs + k * start[j, :, :3],
                        assume_a="pos",
                        check_finite=False,
                    )
                    totals = solve(
                        summ + penalty[j],
                        pace_rhs + k * start[j, :, 3:],
                        assume_a="pos",
                        check_finite=False,
                    )
                    fit.append(np.c_[strength, totals])
                fit = np.array(fit)
            dirty = False
            for _, _, i, h, a, v, x, z, _ in batch:
                H, A = fit[:, idx[h]], fit[:, idx[a]]
                outputs.append(np.r_[(H - A)[:, :3].ravel(), (H + A)[:, 3:].ravel()])
            for _, _, i, h, a, v, x, z, _ in batch:
                if x is None:
                    continue
                dirty = True
                u, w = idx[h], idx[a]
                margin = x - z - 3.2 * v
                target = np.array(
                    [margin, 20 * np.tanh(margin / 20), np.sign(x - z) - 0.18 * v]
                )
                total = x + z - 144
                for j, k in [(u, w), (w, u)]:
                    graph[j, j] += 1
                    graph[j, k] -= 1
                    rhs[j] += target if j == u else -target
                    pace_rhs[j] += [total, 32 * np.tanh(total / 32), np.sign(total)]
        # Carry the final day's results too.
        for j, k in enumerate(K):
            fit[j, :, :3] = solve(
                graph + penalty[j], rhs + k * start[j, :, :3], assume_a="pos"
            )
            fit[j, :, 3:] = solve(
                2 * np.diag(graph.diagonal()) - graph + penalty[j],
                pace_rhs + k * start[j, :, 3:],
                assume_a="pos",
            )
        prior = {t: fit[:, idx[t]] * 0.65 for t in ids}
        print(y, flush=True)
    return np.array(outputs)


if __name__ == "__main__":
    _, games = load(2027)
    geo = schedule(games, places())
    print("Distance coverage", np.mean(geo[:, 1] != 0), flush=True)
    np.savez(
        "cache/context.npz", geo=geo, ratings=ratings(games), ids=[g[2] for g in games]
    )
