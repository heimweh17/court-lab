import unittest
import json
import math
from unittest.mock import patch
from pathlib import Path
import model
import numpy as np


class Checks(unittest.TestCase):
    def test_no_future_scores_or_boxes(self):
        def replay(score):
            def game(day, i):
                return (
                    day,
                    i,
                    1,
                    2,
                    1,
                    score if i == 1 else 60,
                    70,
                    score,
                    score * np.ones(5),
                    True,
                    0,
                )

            with patch.object(
                model,
                "read",
                return_value=(
                    {1: [], 2: []},
                    [
                        game("2013-11-01", 1),
                        game("2013-11-01", 2),
                        game("2013-11-02", 3),
                    ],
                ),
            ):
                return next(model.replay(2014))[-1]

        a, b = replay(65), replay(90)
        np.testing.assert_equal(a[:2], b[:2])
        self.assertFalse(np.array_equal(a[2], b[2]))

    def test_holdout(self):
        games = json.loads(Path("site/2026.json").read_text())["games"]
        ll = br = hits = 0
        for day, i, h, a, v, x, z, p, *_ in games:
            y = x > z
            ll -= math.log(p if y else 1 - p)
            br += (p - y) ** 2
            hits += (p > 0.5) == y
        report = json.loads(Path("site/audit.json").read_text())["years"]["2026"]
        self.assertEqual(len(games), report[0])
        for value, expected in zip([ll, br, hits], report[1:]):
            self.assertAlmostEqual(value / len(games), expected, places=5)

    def test_catalog(self):
        for year in [2026, 2027]:
            data = json.loads(Path(f"site/{year}.json").read_text())
            ids = set()
            for day, i, h, a, v, x, z, p, stamp, ok in data["games"]:
                self.assertNotIn(i, ids)
                ids.add(i)
                for t in (h, a):
                    self.assertIn(str(t), data["teams"])
                if stamp:
                    self.assertLessEqual(stamp[:10], day)
                if p != None:
                    self.assertTrue(0 < p < 1)
                if x != None:
                    self.assertNotEqual(x, z)

    def test_lock(self):
        from publish import forecast
        from datetime import datetime, timezone

        now = datetime(2027, 1, 1, tzinfo=timezone.utc)
        args = [1, 2, 1, "2027-01-02", now.date(), now]
        p, stamp = forecast(None, 0.6, None, *args)
        prior = [args[3], 3, 1, 2, 1, None, None, p, stamp]
        self.assertTrue(stamp)
        self.assertEqual(forecast(prior, 0.9, 81, *args), (p, stamp))
        self.assertEqual(forecast(prior, 0.9, 81, 2, 1, *args[2:]), (0.9, None))
        self.assertEqual(
            forecast(None, 0.9, None, 1, 2, 1, "2027-01-01", now.date(), now),
            (None, None),
        )
