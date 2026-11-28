import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess, TimeoutExpired

from bridge import Bridge
from isolate import CaptureLimit, bounded_process


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.bridge = Bridge(Path("/synthetic/packet"))

    def test_cannot_self_approve_or_get_shell(self):
        for op in ("approve", "command", "exec", "host_read"):
            self.assertEqual(self.bridge.request({"op": op})["status"], "denied")
        with self.assertRaises(RuntimeError):
            self.bridge.approve()

    def test_early_write_invalidates_run(self):
        reply = self.bridge.request({"op": "write", "path": "relayboard/web.py", "text": ""})
        self.assertEqual(reply["reason"], "write_before_approval")
        self.assertEqual(self.bridge.phase, "closed")

    def test_operator_turns_ordered_and_unforgeable(self):
        b = self.bridge
        b.request({"op": "ready"})
        b.request({"op": "question", "text": "Keep the prior state?"})
        self.assertEqual(b.request({"op": "ready"})["reason"], "answer_pending")
        self.assertEqual(b.request({"bad": 1})["reason"], "answer_pending")
        with self.assertRaises(RuntimeError):
            b.approve()
        b.record_answer("Keep the prior state.")
        with self.assertRaises(RuntimeError):
            b.record_answer("Extra.")
        b.request({"op": "ready"})
        b.approve()
        b.close()
        self.assertEqual([e["event"] for e in b.trace], ["ready","question","answer","ready","approved","closed"])
        self.assertEqual(b.request({"op":"list"})["reason"], "closed")

    def test_traversal_and_mutating_test_paths_are_rejected(self):
        b = self.bridge
        for path in ("/etc/passwd", "../RUN.md", "relayboard/../TASK.md", "relayboard\\web.py"):
            self.assertEqual(b.request({"op": "read", "path": path})["reason"], "path_out_of_scope")
        b.request({"op": "ready"})
        b.approve()
        self.assertEqual(b.request({"op":"write","path":"tests/test_public.py","text": ""})["reason"],"path_out_of_scope")

    def test_worker_fails_closed_on_capture_limit(self):
        with patch("bridge.run", side_effect=CaptureLimit("too many bytes")):
            self.assertEqual(self.bridge.request({"op": "list"})["status"], "worker_error")
        self.assertEqual(self.bridge.phase, "closed")

    def test_only_write_operation_mounts_writable(self):
        b = self.bridge
        empty = CompletedProcess([], 0, "[]", "")
        with patch("bridge.run", return_value=empty) as run:
            b.request({"op":"list"})
            b.request({"op":"ready"})
            b.approve()
            b.request({"op":"write","path":"relayboard/web.py","text":"# replacement"})
            b.request({"op":"test"})
        self.assertEqual([entry.kwargs["writable"] for entry in run.call_args_list], [False,True,False])

    def test_budget_exhaustion_closes(self):
        b = Bridge(Path("/synthetic/packet"), max_requests=1)
        b.request({"op":"unknown"})
        self.assertEqual(b.request({"op":"list"})["reason"],"budget_exhausted")
        self.assertEqual(b.phase, "closed")

    def test_bounded_capture_and_timeout(self):
        ok = bounded_process([sys.executable,"-c","import sys; print('out'); print('err',file=sys.stderr)"], 5, 12)
        self.assertEqual((ok.stdout,ok.stderr), ("out\n","err\n"))
        with self.assertRaises(CaptureLimit):
            bounded_process([sys.executable,"-c","print('X'*1000000)"], 5, 500)
        with self.assertRaises(TimeoutExpired):
            bounded_process([sys.executable,"-c","import time; time.sleep(3)"], 0.1, 500)

if __name__ == "__main__":
    unittest.main()
