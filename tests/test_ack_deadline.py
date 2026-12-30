"""Regressions for ack deadline."""

import json
import unittest
from pathlib import Path

from cancelboundarylab import analyze

ROOT = Path(__file__).resolve().parents[1] / "examples"


def example(name="ack_deadline"):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))


class AckDeadlineTests(unittest.TestCase):
    def test_published_report_and_input_stability(self):
        data = example()
        self.assertEqual(analyze(data, ROOT), example("ack_deadline.report"))
        self.assertEqual(data, example())

    def test_interleaved_events_and_inclusive_deadline(self):
        report = analyze(example(), ROOT)
        self.assertEqual(report["summary"]["overdue_acks"], 1)
        self.assertTrue(analyze(dict(example(), max_ack_gap=2), ROOT)["ok"])

    def test_pending_age_and_stream_gaps(self):
        data = example()
        data["allow_inflight"] = True
        data["events"] = data["events"][:3]
        self.assertTrue(analyze(data, ROOT)["ok"])
        data["events"][-1]["seq"] = 100
        got = analyze(data, ROOT)
        self.assertFalse(got["ok"])
        self.assertEqual(got["details"]["ack_windows"][0]["gap"], 99)

    def test_finish_without_ack_is_a_separate_outcome(self):
        data = example()
        data["events"][3]["kind"] = "finish"
        report = analyze(data, ROOT)
        self.assertEqual(report["details"]["violations"][0]["reason"], "finish_without_ack")
        self.assertEqual(report["summary"]["overdue_acks"], 0)
        del data["max_ack_gap"]
        self.assertTrue(analyze(data, ROOT)["ok"])

    def test_invalid_request_cannot_restart_timer(self):
        data = example("clean")
        data["events"][2] = {"task": "a", "kind": "cancel_request", "seq": 2}
        got = analyze(dict(data, max_ack_gap=1), ROOT)
        self.assertEqual(got["summary"]["violations"], 2)
        for value in (True, None, -1):
            with self.assertRaises(ValueError):
                analyze(dict(data, max_ack_gap=value), ROOT)
