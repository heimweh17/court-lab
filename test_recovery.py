import json
from datetime import datetime, timedelta
from unittest import TestCase, mock
from importlib.util import module_from_spec, spec_from_file_location

import qstash_setup as qs

spec = spec_from_file_location("backstop", ".github/backstop.py")
guard = module_from_spec(spec)
spec.loader.exec_module(guard)


class Recovery(TestCase):
    @mock.patch.dict("os.environ", GITHUB_REPOSITORY="example/test")
    def test_missing_or_active(self):
        guard.now = datetime(2026, 12, 31, 12, tzinfo=guard.ET)
        start = guard.now.replace(hour=7)
        for age, conclusion, should_dispatch in [
            (30, "failure", False), (61, "failure", True),
            (360, "success", True), (130, "success", False),
            (90, None, False),
        ]:
            run = dict(created_at=(guard.now - timedelta(minutes=age)).isoformat(),
                       status="completed" if conclusion else "in_progress", conclusion=conclusion)
            with mock.patch.object(guard, "gh", return_value=json.dumps({"workflow_runs": [run]})) as gh:
                guard.ensure("refresh", start, 60)
                self.assertEqual(gh.call_count, 1 + int(should_dispatch))

    @mock.patch("qstash_setup.time.sleep")
    def test_install(self, sleep):
        for outcome in ("success", "failure"):
            client = mock.Mock()
            run = dict(id=123, display_title="Basketball scoreboard · qstash",
                       status="completed", conclusion=outcome, html_url="sample")
            response = client.get.return_value
            response.status_code = 200
            response.json.side_effect = [{"state":"active"}, {"workflow_runs":[]}, {"workflow_runs":[run]}]
            client.post.return_value.status_code = 200
            client.post.return_value.json.return_value = {"scheduleId":qs.NAME}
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
                self.assertTrue(last.args[0].endswith(qs.TARGET + "/dispatches"))
                self.assertFalse(last.kwargs["allow_redirects"])
