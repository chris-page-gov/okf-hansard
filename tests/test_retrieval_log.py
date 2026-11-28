"""Offline privacy and correlation checks for the private-log CLI."""
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "correlate_retrieval_log.py"
module = runpy.run_path(str(SCRIPT))
TRIAL = "123e4567-e89b-42d3-a456-426614174000"
TIME = "2026-11-28T15:41:45.138Z"


class RetrievalLogTests(unittest.TestCase):
    def test_no_match_and_unparseable_are_distinct(self):
        parsed = [("GET", "/public.html", 200, TIME)]
        self.assertEqual(module["correlate"](parsed, TRIAL), {
            "matched_requests": 0, "observation": "zero_observed", "events": []})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.json"
            path.write_text("{}")
            output = StringIO()
            with redirect_stdout(output):
                module["main"]([str(path), "--trial", TRIAL])
            self.assertEqual(json.loads(output.getvalue())["observation"], "no_parseable_logs")

    def test_invalid_events_and_unrelated_url_fields_are_excluded(self):
        self.assertEqual("no_parseable_logs", module["correlate"]([("GET", "/", 999, TIME)], TRIAL)["observation"])
        for url in (f"https://{TRIAL}.test/day", f"/day.html#part-{TRIAL}"):
            self.assertFalse(module["has_trial"](url, TRIAL))
        path = f"/mirror/context/2026-11-25/trial-{TRIAL}.html"
        answer = module["correlate"]([("GET", path, 200, "2026-11-28T16:41:45.138+01:00")], TRIAL)
        self.assertEqual("day_list", answer["events"][0]["stage"])
        self.assertEqual(TIME, answer["events"][0]["time"])

    def test_coded_collection_and_its_two_topic_resources_are_separate(self):
        targets = [f"/trial-{TRIAL}.json", f"/okf-hansard/november/trial-{TRIAL}.txt",
                   f"/okf-hansard/november/matches/trial-{TRIAL}.json"]
        receipt = module["correlate"]([("GET", p, 200, TIME) for p in targets], TRIAL)
        self.assertEqual([row["stage"] for row in receipt["events"]],
                         ["collection", "topic_evidence", "match_excerpts"])

    def test_uuid_whole_token_path_and_query(self):
        exact = f"/trial-{TRIAL}.html?seen=1"
        self.assertTrue(module["has_trial"](exact, TRIAL))
        self.assertTrue(module["has_trial"](f"/lookup?id={TRIAL}", TRIAL))
        self.assertFalse(module["has_trial"](f"/trial-{TRIAL[:-1]}1.html", TRIAL))
        self.assertFalse(module["has_trial"](f"/trial-{TRIAL}a.html", TRIAL))

    def test_repeated_delivery_is_counted_and_output_is_allowlisted(self):
        path = f"/private/{TRIAL}.json?user=secret"
        result = module["correlate"]([("GET", path, 200, TIME), ("GET", path, 200, TIME)], TRIAL)
        self.assertEqual(result["matched_requests"], 2)
        self.assertEqual(result["observation"], "observed")
        self.assertEqual(result["events"], [
            {"stage": "json", "method": "GET", "status": 200, "time": TIME},
            {"stage": "json", "method": "GET", "status": 200, "time": TIME},
        ])
        self.assertNotIn(TRIAL, json.dumps(result))
        self.assertNotIn("secret", json.dumps(result))

    def test_both_observed_sites_schemas_are_supported(self):
        for key, time_key in (("log_events", "utc"), ("site_log", "time")):
            with self.subTest(key=key):
                row = {"method": "GET", "path": f"/context/{TRIAL}.html", "status": 200, time_key: TIME}
                with tempfile.TemporaryDirectory() as tmp:
                    source = Path(tmp) / "result.json"
                    source.write_text(json.dumps({key: [row], "trial_code": "must not leak"}))
                    result = module["correlate"](module["read_records"](source), TRIAL)
                    self.assertEqual(result["matched_requests"], 1)
                    self.assertNotIn("must not leak", json.dumps(result))

    def test_jsonl_and_combined_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "events.jsonl"
            source.write_text(json.dumps({"method": "GET", "path": f"/x/{TRIAL}.html",
                                          "status": 200, "time": TIME}) + "\n")
            self.assertEqual(len(module["read_records"](source)), 1)
            source.write_text(f'127.0.0.1 - - [28/Nov/2026:15:41:45 +0000] "GET /x/{TRIAL}.html HTTP/1.1" 200 123\n')
            rows = module["read_records"](source)
            self.assertEqual(module["correlate"](rows, TRIAL)["matched_requests"], 1)


if __name__ == "__main__":
    unittest.main()
