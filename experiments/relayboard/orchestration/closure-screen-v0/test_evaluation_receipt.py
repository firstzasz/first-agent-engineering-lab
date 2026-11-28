import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from controller import Controller, VERSION, canonical
from evaluation_receipt import file_hash, file_inventory, record, replay_inventory
from rehearse import evaluate

SOURCE = "relayboard/web.py"


def write_trace():
    bridge = Mock()
    bridge.phase = "questions"
    bridge.request.side_effect = [
        {"status": "awaiting_approval"},
        {"status": "ok", "exit": 0},
        {"status": "ok", "exit": 2},
        {"status": "ok", "exit": 0},
    ]
    control = Controller(bridge)

    def send(seq, op, **kw):
        control.exchange(canonical({"protocol": VERSION, "seq": seq, "request": {"op": op, **kw}}))

    send(1, "ready")
    control.approve()
    bridge.phase = "implementation"
    send(2, "write", path=SOURCE, text="first")
    send(3, "write", path="relayboard/missing.py", text="rejected")
    send(4, "write", path=SOURCE, text="สุดท้าย\n")
    send(5, "finish")
    return control.seal()


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.seal = write_trace()
        self.tail = json.loads(self.seal)["tail"]
        self.initial = {SOURCE: file_hash(b"old"), "tests/test.py": file_hash(b"test")}
        self.candidate = {**self.initial, SOURCE: file_hash("สุดท้าย\n".encode())}

    def evidence(self, *, candidate=None, copied=None, outcome=None, run="E01"):
        return record(run, "a"*64, self.seal, self.tail, self.initial,
                      self.candidate if candidate is None else candidate,
                      self.candidate if copied is None else copied, "b"*64,
                      {"public_exit": 0, "evaluator_exit": 0,
                       "oracle": {"scenario": "RD-C1-v0", "passed": True, "failures": []}}
                      if outcome is None else outcome)

    def test_replay_only_accepted_and_last_write(self):
        self.assertEqual(replay_inventory(self.initial, self.seal, self.tail), self.candidate)
        self.assertEqual(self.evidence()["failures"], [])

    def test_wrong_seal_tail(self):
        with self.assertRaisesRegex(ValueError, "trusted transcript tail"):
            replay_inventory(self.initial, self.seal, "a"*64)

    def test_changed_non_source_file_or_untracked_file(self):
        for changed in ({"tests/test.py": file_hash(b"fake")}, {"extra": file_hash(b"new")}):
            with self.subTest(changed=changed), self.assertRaisesRegex(ValueError, "accepted writes"):
                self.evidence(candidate={**self.candidate, **changed})

    def test_red_result_kept_as_red(self):
        receipt = self.evidence(outcome={"public_exit": 1, "evaluator_exit": 1,
            "oracle": {"scenario": "RD-C1-v0", "passed": False, "failures": ["test_failure"]}})
        self.assertEqual((receipt["public_exit"], receipt["evaluator_exit"]), (1, 1))
        self.assertEqual(receipt["failures"], ["test_failure"])

    def test_wrong_scenario_or_fabricated_pass_flag_is_inconsistent(self):
        with self.assertRaisesRegex(ValueError, "evaluator outcome"):
            self.evidence(run="E02")
        with self.assertRaisesRegex(ValueError, "evaluator outcome"):
            self.evidence(outcome={"public_exit": 0, "evaluator_exit": 1,
                "oracle": {"scenario": "RD-C1-v0", "passed": True, "failures": []}})

    def test_mismatched_copy_not_eligible(self):
        with self.assertRaisesRegex(ValueError, "same candidate"):
            self.evidence(copied=self.initial)

    def test_copy_hook_can_block_before_evaluator_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            worker = root / "worker"
            worker.mkdir()
            (worker / "candidate.py").write_text("candidate")
            def stop(target):
                self.assertEqual(file_inventory(target), file_inventory(worker))
                raise ValueError("stop before evaluation")
            with self.assertRaisesRegex(ValueError, "stop before evaluation"):
                evaluate(worker, "RD-C1", root / "nonexistent", root / "copy", inspect_copy=stop)

    def test_inventory_rejects_links_without_reading_targets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "link").symlink_to(root / "missing")
            with self.assertRaisesRegex(ValueError, "linked"):
                file_inventory(root)


if __name__ == "__main__":
    unittest.main()
