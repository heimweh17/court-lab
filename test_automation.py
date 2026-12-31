import json
import unittest
from datetime import date
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression

from scoreboard import parse
from weekly import cutoff, eligible, fit


class Automation(unittest.TestCase):
    def test_reviewed_only(self):
        from verify import verify

        frozen = json.loads(Path("analysis/inputs.json").read_text())
        accepted = json.loads(Path("analysis/reviewed-inputs.json").read_text())
        verify(frozen, frozen)
        actual = dict(frozen, **{k: v["sha256"] for k, v in accepted.items()})
        verify(actual, frozen)
        key = next(iter(accepted))
        actual[key] = "unexpected revision"
        with self.assertRaisesRegex(ValueError, key):
            verify(actual, frozen)
        del actual[key]
        with self.assertRaisesRegex(ValueError, key):
            verify(actual, frozen)

    def test_week(self):
        self.assertEqual(cutoff(date(2026, 12, 27)), "2026-12-20")
        self.assertEqual(cutoff(date(2026, 12, 28)), "2026-12-27")
        self.assertEqual(cutoff(date(2026, 12, 30)), "2026-12-27")
        g = ["2026-12-27", 1, 2, 3, 1, None, None]
        self.assertFalse(eligible([g], "2026-12-27"))
        self.assertTrue(eligible([g], "2026-12-20"))

    def test_fit(self):
        rng = np.random.default_rng(9)
        X = rng.normal(size=(150, 4))
        y = X[:, 1] + rng.normal(size=150) > 0
        m = LogisticRegression(C=1 / 200, fit_intercept=False, tol=1e-10).fit(
            X / X.std(0), y
        )
        np.testing.assert_allclose(fit(X, y, 200), m.coef_[0] / X.std(0), atol=1e-6)

    def test_feed(self):
        g = ["2026-12-27", 99, 2, 3, 1, None, None, 0.71, "lock", False]
        c = {
            "date": "2026-12-28T02:00Z",
            "neutralSite": False,
            "competitors": [
                {"team": {"id": t}, "homeAway": k, "score": s, "linescores": []}
                for t, k, s in [(3, "away", 30), (2, "home", 36)]
            ],
        }
        status = {"period": 1, "type": {"name": "STATUS_IN_PROGRESS", "state": "in"}}
        event = {"id": 99, "competitions": [c], "status": status}
        self.assertEqual(parse(event, g)["score"], [36, 30])
        for j, value in enumerate(["2026-12-28", 100, 3, 2, 0]):
            copy = g.copy()
            copy[j] = value
            self.assertIsNone(parse(event, copy))
        status["type"] = {"name": "STATUS_FINAL", "state": "post"}
        self.assertIsNone(parse(event, g))
        status["period"] = 2
        self.assertTrue(parse(event, g)["final"])
        self.assertEqual(g[5:9], [None, None, 0.71, "lock"])

    def test_locked(self):
        ledger = Path("analysis/weekly/forecasts.json")
        if ledger.exists():
            for k, r in json.loads(ledger.read_text()).items():
                self.assertLess(r["cutoff"], k.split("/")[1])
                self.assertTrue(0 <= r["weekly"] <= 1)
