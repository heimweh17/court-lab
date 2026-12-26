import json
import unittest
from pathlib import Path
from unittest.mock import patch

from form_study import test_temporal as check_order
from shift_track import evaluate


class Refinement(unittest.TestCase):
    def test_order(self):
        check_order()

    def test_shift_scoring(self):
        source = json.loads(Path("analysis/shift-shadow.json").read_text())
        key = next(iter(source))
        i, d, h, a, v = key.split("/")
        game = [d, int(i), int(h), int(a), int(v), 78, 66]
        with patch.object(Path, "write_text") as write:
            evaluate([game])
            report = json.loads(write.call_args.args[0])
            self.assertEqual(report["shift"][0], 1)
            self.assertAlmostEqual(
                report["shift"][1] - report["blend"][1],
                report["delta"][0],
                delta=1.1e-6,
            )
            write.reset_mock()
            evaluate([[*game[:5], None, None]])
            write.assert_not_called()

    def test_dates(self):
        polls = json.loads(Path("analysis/poll-inputs.json").read_text())
        for season in polls["years"].values():
            for k in ("ap", "coaches"):
                p = season[k]
                if p and p.get("date"):
                    self.assertLess(p["date"], season["opening"])
