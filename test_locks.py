"""Round-trip and time-boundary tests for forecast publication."""

from datetime import datetime
from unittest import TestCase

from details import frozen, results_by_team, with_form
from publish import archive_changes, forecast, previous, usable_lock


class LockTests(TestCase):
    stamp = "2026-12-26T17:46:34+00:00"
    game = ["2026-12-29", 401911067, 113, 2006, 1, None, None, 0.339796, stamp, False]
    now = datetime.fromisoformat("2026-12-31T18:00:00+00:00")

    def test_postponed_or_advanced(self):
        for day in ["2026-12-30", "2026-12-27"]:
            result = forecast(
                self.game, 0.6, 83, 113, 2006, 1, day, self.now.date(), self.now
            )
            self.assertEqual(result, (0.339796, self.stamp))
        for day in ["2026-12-26", "2026-12-25"]:
            result = forecast(
                self.game, 0.6, 83, 113, 2006, 1, day, self.now.date(), self.now
            )
            self.assertEqual(result, (0.6, None))
        self.assertFalse(usable_lock(self.game, 113, 2006, 0, "2026-12-30"))
        self.assertFalse(usable_lock(self.game, 2006, 113, 1, "2026-12-30"))

    def test_midnight_eastern(self):
        game = self.game.copy()
        game[8] = "2026-12-29T04:59:59+00:00"
        self.assertTrue(usable_lock(game, *game[2:5], game[0]))
        game[8] = "2026-12-29T05:00:00+00:00"
        self.assertFalse(usable_lock(game, *game[2:5], game[0]))

    def test_snapshot_roundtrip(self):
        g = self.game
        key = [g[0], *g[2:5], g[8]]
        old = [None] * 9 + [
            [[1, 110, 99, 3, 2, 70], [2, 109, 100, 2, 4, 71]],
            [78, 82],
            False,
            key,
        ]
        before = {g[1]: g}
        details = {str(g[1]): old}
        history = archive_changes({}, before, [], details)
        archive_changes(history, before, [], details)
        items = history[str(g[1])]
        self.assertEqual(len(items), 1)
        moved = ["2026-12-30", *key[1:]]
        self.assertEqual(previous(None, items, *g[2:5], moved[0]), g)
        self.assertEqual(frozen(None, moved, True, items), old[9:11])
        self.assertEqual(frozen(old, moved, True, []), old[9:11])
        self.assertIsNone(previous(None, items, *g[2:5], "2026-12-25"))
        self.assertIsNone(frozen(old, [*moved[:-1], None], True, items))

    def test_verified_prefix_only(self):
        games = [
            [f"2026-12-{n}", n, 1, 2, 1, x, 75]
            for n, x in enumerate([80, 81, 60, 60, 80, 80, 50], start=18)
        ]
        log = results_by_team(games)
        side = [3, 101, 98, 4, 2, 68]
        filled = with_form(side, log[1], "2026-12-30", self.stamp)
        self.assertEqual(filled[6], [3, 2])
        self.assertEqual(with_form(filled, [], "2026-12-30", self.stamp), filled)
        self.assertIsNone(with_form(side, log[2], "2026-12-30", self.stamp)[6])
        self.assertIsNone(with_form(side, log[1], "2026-12-23", None)[6])
        self.assertIsNone(
            with_form(side, log[1], "2026-12-30", "2026-12-22T18:30:00Z")[6]
        )
