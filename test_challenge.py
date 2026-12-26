"""Sanity checks and perturbation tests for retrospective forecasts."""

import unittest
from unittest.mock import patch

import numpy as np

from context_features import ratings, schedule
from paired import paired
from possessions import NAMES, roll
from rotation_study import rotations


class ForecastTests(unittest.TestCase):
    def test_paired(self):
        days = ["2026-01-01"] * 2 + ["2026-01-02"]
        y = [1, 0, 1]
        q = [0.9, 0.1, 0.1]
        d, lo, hi = paired(y, [0.5] * 3, q, days)
        self.assertAlmostEqual(d, (2 * np.log(0.5 / 0.9) + np.log(0.5 / 0.1)) / 3)
        self.assertAlmostEqual(lo, np.log(0.5 / 0.9))
        self.assertAlmostEqual(hi, np.log(0.5 / 0.1))
        for bad in ([1, 0, 2], [1, 0]):
            with self.assertRaises(ValueError):
                paired(bad, [0.5] * 3, q, days)
        with self.assertRaises(ValueError):
            paired(y, [1.1] * 3, q, days)

    def test_no_same_day_or_scheduled_results(self):
        def run(points):
            games = [
                [2014, "2013-12-01", 1, 1, 2, 1, points, 70, True],
                [2014, "2013-12-01", 2, 2, 1, 1, 77, 60, True],
                [2014, "2013-12-03", 3, 1, 2, 1, None, None, False],
                [2014, "2013-12-04", 4, 1, 2, 1, None, None, False],
            ]
            with patch(
                "context_features.rows",
                return_value=[(i, "A", "OH", False) for i in range(1, 5)],
            ):
                geo = schedule(games, {("OH", "a"): (40, -80)})
            events = {1: (1, 2, points, 70, np.full(len(NAMES), points))}
            form = roll(games, events)[0]
            progress = rotations(games)[1]
            self.assertListEqual(progress.tolist(), [0, 0, 2, 2])
            return np.c_[ratings(games), form, geo]

        a, b = run(50), run(85)
        np.testing.assert_array_equal(a[:2], b[:2])
        self.assertFalse(np.allclose(a[2], b[2]))
        np.testing.assert_array_equal(a[2, :18], a[3, :18])


if __name__ == "__main__":
    unittest.main()
