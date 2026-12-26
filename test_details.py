import json
from pathlib import Path
from unittest import TestCase
from collections import Counter
from itertools import groupby


class DetailTests(TestCase):
    def test_supplements(self):
        for y in [2026, 2027]:
            base = json.loads(Path(f"site/{y}.json").read_text())
            extra = json.loads(Path(f"site/details-{y}.json").read_text())
            self.assertEqual(len(base["games"]), len(extra["games"]))
            self.assertEqual(extra["weeks"][-1][0], base["through"])
            self.assertEqual(
                extra["weeks"][-1][1],
                sorted(
                    sorted(map(int, base["teams"])),
                    key=lambda t: -base["teams"][str(t)][8],
                ),
            )
            self.assertTrue(all(row[0] < y for row in extra["history"]))
            played = Counter()
            for day, group in groupby(base["games"], key=lambda g: g[0]):
                batch = list(group)
                for d, i, h, a, v, x, z, p, lock, _ in batch:
                    row = extra["games"][str(i)]
                    self.assertEqual(row[-1], [day, h, a, v, lock])
                    self.assertEqual(row[11], x is not None)
                    self.assertTrue(all(0 < n < 200 for n in row[10]))
                    for k, t in enumerate((h, a)):
                        games = sum(row[9][k][3:5])
                        self.assertLessEqual(games, played[t])
                        if row[6]:
                            self.assertEqual(sum(row[6][k]), [x, z][k])
                        b = row[7][k]
                        if b:
                            self.assertEqual(2 * b[0] + b[2] + b[4], [x, z][k])
                        if x is None:
                            self.assertFalse(row[6] or b or row[8][k])
                for g in batch:
                    if g[5] is not None:
                        played.update(g[2:4])
