import json
from datetime import datetime, timedelta
from unittest import TestCase, mock
from importlib.util import module_from_spec, spec_from_file_location

import qstash_setup as qs

spec = spec_from_file_location("backstop", ".github/backstop.py")
guard = module_from_spec(spec)
spec.loader.exec_module(guard)


class Recovery(TestCase):
    def test_moved_game(self):
        from ledger_keys import key_for, eligible_record

        stamp = "2026-12-26T17:46:34+00:00"
        old = ["2026-12-29", 101, 12, 34, 1, None, None, 0.34, stamp]
        with mock.patch("ledger_keys.archive", return_value={"101": [{"game": old}]}):
            key = key_for("2026-12-30", 101, 12, 34, 1, 0.34, stamp)
            self.assertEqual(key, "101/2026-12-29/12/34/1")
            self.assertNotEqual(key_for("2026-12-30", 101, 12, 34, 1, 0.35, stamp), key)
            self.assertTrue(eligible_record(key, "2026-12-30", stamp))
            self.assertFalse(eligible_record(key, "2026-12-26", stamp))
            self.assertFalse(eligible_record(key, "2026-12-30", "2026-12-29T17:00:00Z"))

    @mock.patch.dict("os.environ", GITHUB_REPOSITORY="example/test")
    def test_missing_or_active(self):
        guard.now = datetime(2026, 12, 31, 12, tzinfo=guard.ET)
        start = guard.now.replace(hour=7)
        for age, conclusion, should_dispatch in [
            (30, "failure", False),
            (61, "failure", True),
            (360, "success", True),
            (130, "success", False),
            (90, None, False),
        ]:
            run = dict(
                created_at=(guard.now - timedelta(minutes=age)).isoformat(),
                status="completed" if conclusion else "in_progress",
                conclusion=conclusion,
            )
            with mock.patch.object(
                guard, "gh", return_value=json.dumps({"workflow_runs": [run]})
            ) as gh:
                guard.ensure("refresh", start, 60)
                self.assertEqual(gh.call_count, 1 + int(should_dispatch))

    @mock.patch("qstash_setup.NAME", "court-test")
    @mock.patch("qstash_setup.time.sleep")
    def test_install(self, sleep):
        for outcome in ("success", "failure"):
            client = mock.Mock()
            run = dict(
                id=123,
                display_title="Basketball scoreboard · qstash",
                status="completed",
                conclusion=outcome,
                html_url="sample",
            )
            response = client.get.return_value
            response.status_code = 200
            response.json.side_effect = [
                {"state": "active"},
                {"workflow_runs": []},
                {"workflow_runs": [run]},
            ]
            client.post.return_value.status_code = 200
            client.post.return_value.json.return_value = {"scheduleId": qs.NAME}
            args = ("https://qstash.upstash.io", "sample", "github_pat_example", client)
            if outcome == "failure":
                with self.assertRaises(RuntimeError):
                    qs.setup(*args)
                self.assertEqual(client.post.call_count, 1)
            else:
                qs.setup(*args)
                self.assertEqual(client.post.call_count, 2)
                last = client.post.call_args
                self.assertEqual(last.kwargs["headers"]["Upstash-Cron"], qs.CRON)
                for request in client.post.call_args_list:
                    self.assertEqual(
                        request.kwargs["headers"]["Upstash-Redact-Fields"],
                        "header[Authorization]",
                    )
                self.assertEqual(last.kwargs["headers"]["Upstash-Schedule-Id"], qs.NAME)
                self.assertTrue(last.args[0].endswith(qs.TARGET + "/dispatches"))
                self.assertFalse(last.kwargs["allow_redirects"])
