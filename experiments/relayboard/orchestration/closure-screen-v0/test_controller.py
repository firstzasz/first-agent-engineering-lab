import json
import unittest
from pathlib import Path

from bridge import Bridge
from controller import VERSION, Controller, blinded_questions, canonical


def frame(seq, **request):
    return canonical({"protocol": VERSION, "seq": seq, "request": request})


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.c = Controller(Bridge(Path("/synthetic/packet")))

    def ask(self, seq, **request):
        return json.loads(self.c.exchange(frame(seq, **request)))

    def close_valid(self):
        self.assertEqual(self.ask(1, op="question", text="Preserve the setting?")["status"], "awaiting_operator")
        self.c.respond("Keep it.")
        self.assertEqual(self.ask(2, op="ready")["status"], "awaiting_approval")
        self.c.approve()
        self.assertEqual(self.ask(3, op="finish")["status"], "finished_pending_evaluation")
        return self.c.seal()

    def test_blind_export_excludes_answers_and_model_context(self):
        out = blinded_questions(self.close_valid(), "J7")
        self.assertEqual(out, {"label":"J7", "questions":[{"index":1,"text":"Preserve the setting?"}]})
        self.assertNotIn("Keep it", json.dumps(out))

    def test_identical_resend_does_not_duplicate_question(self):
        f = frame(1,op="question",text="Preserve?")
        self.assertEqual(self.c.exchange(f),self.c.exchange(f))
        self.c.respond("Yes.")
        self.assertEqual(self.c.exchange(f),self.c.exchange(f))
        self.ask(2,op="ready")
        self.c.approve()
        g = frame(3,op="finish")
        self.assertEqual(self.c.exchange(g),self.c.exchange(g))
        self.assertEqual(len(blinded_questions(self.c.seal(),"S")["questions"]),1)

    def test_wrong_sequence_and_changed_replay_invalidate(self):
        self.ask(1,op="ready")
        self.assertEqual(self.ask(1,op="finish")["reason"],"invalid_model_frame")
        with self.assertRaises(ValueError):
            blinded_questions(self.c.seal(),"S")

    def test_duplicate_fields_surrogates_oversize_fail_closed(self):
        for message in (b'{"seq":1,"seq":2}', b'{"bad":"\\ud800"}', b'{"bad":1e999}', b'x'*70000):
            with self.subTest(size=len(message)):
                c = Controller(Bridge(Path("/synthetic/packet")))
                reply = json.loads(c.exchange(message))
                self.assertEqual(reply["reason"],"invalid_model_frame")
                with self.assertRaises(ValueError):
                    blinded_questions(c.seal(),"S")

    def test_unauthorized_event_and_early_finalize(self):
        self.assertEqual(self.ask(1,op="approve")["status"],"denied")
        self.assertEqual(self.ask(2,op="finish")["reason"],"finished_before_approval")
        self.assertEqual(self.ask(3,op="ready")["reason"],"closed")

    def test_cannot_seal_open_or_modify_closed_transcript(self):
        with self.assertRaises(RuntimeError):
            self.c.seal()
        sealed = self.close_valid()
        with self.assertRaises(RuntimeError):
            self.c.respond("late")
        self.assertEqual(sealed,self.c.seal())

    def test_hash_chain_detects_changed_or_removed_record(self):
        sealed = json.loads(self.close_valid())
        for mutation in ["edit","delete"]:
            with self.subTest(mutation=mutation):
                bad = json.loads(json.dumps(sealed))
                if mutation == "edit":
                    bad["records"][0]["payload"]["request"]["text"] = "Changed."
                else:
                    bad["records"].pop(0)
                with self.assertRaises(ValueError):
                    blinded_questions(canonical(bad),"S")


if __name__ == "__main__":
    unittest.main()
