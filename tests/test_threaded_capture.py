"""Capture actual local threaded effects around cancellation barriers."""

import threading
import unittest
from pathlib import Path

from cancelboundarylab import analyze


class ThreadedCapture(unittest.TestCase):
    def test_cancellation_release_order(self):
        for protect in (True, False):
            self.run_case(protect)

    def run_case(self, protect):
        events = []
        lock = threading.Lock()
        ready = threading.Event()
        proceed = threading.Event()
        cancel = threading.Event()
        effects = []

        def emit(kind, **extra):
            with lock:
                events.append({"seq": len(events), "task": "worker", "kind": kind, **extra})

        def worker():
            emit("start")
            ready.set()
            if not proceed.wait(3):
                return
            if not (protect and cancel.is_set()):
                effects.append("local-only")
                emit("effect", effect_id="local")

        task = threading.Thread(target=worker, daemon=True)
        task.start()
        try:
            self.assertTrue(ready.wait(3))
            emit("cancel_request")
            cancel.set()
            emit("cancel_ack")
            proceed.set()
        finally:
            proceed.set()
            task.join(3)
        self.assertFalse(task.is_alive())
        result = analyze({"events": events}, Path("."))
        self.assertEqual(result["ok"], protect)
        self.assertEqual(len(effects), 0 if protect else 1)
