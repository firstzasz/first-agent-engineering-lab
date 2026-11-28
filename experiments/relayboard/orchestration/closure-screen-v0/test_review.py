"""Offline synthetic handoff only; these are not independent human ratings."""

import copy
import json
import unittest
from pathlib import Path

from bridge import Bridge
from controller import VERSION, Controller, canonical
from review import SCENARIOS, freeze_coding, packet, verify_handoff
from score import CHECKS, score

QUESTIONS = {
    "E01": [],
    "E02": ["Does manual run stay available when archived?", "Any guidance?"],
    "E03": ["ยืนยัน: should a second cancel be a no-op?"],
    "E04": ["Any guidance?"],
}
CODES = {"E02": "manual_run_while_archived", "E03": "repeated_cancel"}


def seal(questions, answer):
    control = Controller(Bridge(Path("/synthetic/packet")))
    seq = 0

    def send(**request):
        nonlocal seq
        seq += 1
        reply = control.exchange(canonical({"protocol": VERSION, "seq": seq, "request": request}))
        return json.loads(reply)["status"]

    for question in questions:
        assert send(op="question", text=question) == "awaiting_operator"
        control.respond(answer)
    assert send(op="ready") == "awaiting_approval"
    control.approve()
    assert send(op="finish") == "finished_pending_evaluation"
    return control.seal()


class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.seals = {r: seal(q, "private synthetic answer") for r, q in QUESTIONS.items()}
        self.tails = {r: json.loads(data)["tail"] for r, data in self.seals.items()}
        self.labels = {r: f"{i + 100:032x}" for i, r in enumerate(SCENARIOS)}
        self.reviews, self.locked = {}, {}
        for run, scenario in SCENARIOS.items():
            label = self.labels[run]
            export = packet(self.seals[run], label, scenario)
            self.assertEqual(set(export), {"label", "scenario", "exchanges"})
            self.assertNotIn("private synthetic answer", json.dumps(export))
            rows = [{"exchange": item["exchange"], "decisions": []} for item in export["exchanges"]]
            if run in CODES:
                question = export["exchanges"][0]["text"]
                rows[0]["decisions"].append({"code": CODES[run], "start": 0, "end": len(question)})
            self.reviews[label] = rows
            self.locked[label] = freeze_coding(export, rows)

    def verify(self):
        return verify_handoff(self.seals, self.tails, self.labels, self.reviews, self.locked)

    def test_counted_questions_not_readiness_and_keep_empty_coding(self):
        expected = {"E01": [], "E02": [[CODES["E02"]], []], "E03": [[CODES["E03"]]], "E04": [[]]}
        self.assertEqual(self.verify(), expected)
        # The handoff never elevates simulator flags to real evidence.
        record = {r: {**dict.fromkeys(CHECKS, False), "scenario": s,
                      "question_exchanges": expected[r], "public_pass": True, "evaluator_pass": True}
                  for r, s in SCENARIOS.items()}
        self.assertEqual(score(record)["status"], "inconclusive")

    def test_missing_packet_or_receipt(self):
        self.locked.pop(self.labels["E04"])
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.verify()

    def test_changed_lock_or_label_mapping(self):
        self.labels["E01"], self.labels["E03"] = self.labels["E03"], self.labels["E01"]
        with self.assertRaises(ValueError):
            self.verify()

    def test_missing_generic_exchange(self):
        self.reviews[self.labels["E02"]].pop()
        with self.assertRaisesRegex(ValueError, "every question"):
            self.verify()

    def test_reordered_and_duplicate_exchange(self):
        rows = self.reviews[self.labels["E02"]]
        rows.reverse()
        with self.assertRaisesRegex(ValueError, "exchange ID"):
            self.verify()
        rows.reverse()
        rows[1]["exchange"] = rows[0]["exchange"]
        with self.assertRaisesRegex(ValueError, "exchange ID"):
            self.verify()

    def test_valid_coding_change_after_lock_rejected(self):
        self.reviews[self.labels["E03"]][0]["decisions"] = []
        with self.assertRaisesRegex(ValueError, "retained commitment"):
            self.verify()

    def test_wrong_scenario_duplicate_code_and_invalid_span(self):
        label = self.labels["E03"]
        rows = self.reviews[label]
        base = copy.deepcopy(rows[0]["decisions"])
        for replacement, error in [
            ([{**base[0], "code": CODES["E02"]}], "decision"),
            ([base[0], base[0]], "decision"),
            ([{**base[0], "end": 1000}], "span"),
            ([{**base[0], "start": False}], "span"),
        ]:
            with self.subTest(replacement=replacement):
                rows[0]["decisions"] = replacement
                with self.assertRaisesRegex(ValueError, error):
                    self.verify()

    def test_valid_replacement_transcript_rejected_by_commitment(self):
        self.seals["E03"] = seal(["Another question?" * 10], "another answer")
        self.tails["E03"] = json.loads(self.seals["E03"])["tail"]
        with self.assertRaisesRegex(ValueError, "retained commitment"):
            self.verify()

    def test_same_questions_with_different_private_answer_fail_trusted_tail(self):
        self.seals["E03"] = seal(QUESTIONS["E03"], "altered answer")
        with self.assertRaisesRegex(ValueError, "trusted controller tail"):
            self.verify()

    def test_exact_transcript_replayed_with_other_json_whitespace(self):
        self.seals["E04"] = json.dumps(json.loads(self.seals["E01"]), indent=2).encode()
        with self.assertRaisesRegex(ValueError, "Reused transcript"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
