import copy
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from prepare import build, ORDER, CLOSURE
from score import score, DECISIONS, CHECKS

def example():
    return {run: dict.fromkeys(CHECKS, True) | {
        "scenario": scenario, "public_pass": True, "evaluator_pass": True,
        "question_exchanges": [sorted(DECISIONS[scenario])[:3 if arm == "closure" else 2]],
    } for run, scenario, arm in ORDER}

class ScreenTest(unittest.TestCase):
    def test_gate_can_advance(self):
        self.assertEqual(score(example())["status"], "fresh_transfer_candidate")

    def test_prior_scenario_repetition_is_not_coverage(self):
        results = example()
        duplicate = results["E03"]["question_exchanges"][0][0]
        results["E03"]["question_exchanges"] = [[duplicate], [duplicate]]
        self.assertEqual(score(results)["status"], "stop")

    def test_tie_on_one_scenario_stops(self):
        results = example()
        results["E03"]["question_exchanges"] = copy.deepcopy(results["E01"]["question_exchanges"])
        self.assertEqual(score(results)["status"], "stop")

    def test_exchange_budget_and_evaluator_both_bind(self):
        for reason in ("evaluator", "budget"):
            with self.subTest(reason=reason):
                results = example()
                if reason == "budget":
                    results["E03"]["question_exchanges"].extend([[], [], []])
                else:
                    results["E03"]["evaluator_pass"] = False
                self.assertEqual(score(results)["status"], "stop")

    def test_invalid_fail_closed(self):
        for key, value in (("isolated_worker", False), ("question_exchanges", [[99]]),
                           ("question_exchanges", [["made_up"]]), ("scenario", "RD-C2")):
            with self.subTest(key=key, value=value):
                results = example()
                results["E03"][key] = value
                self.assertEqual(score(results)["status"], "inconclusive")
        results = example()
        del results["E03"]
        self.assertEqual(score(results)["status"], "inconclusive")

    def test_reproducible_and_only_prompt_differs(self):
        with tempfile.TemporaryDirectory() as tmp:
            first, second = Path(tmp) / "a", Path(tmp) / "b"
            build(first)
            build(second)
            a = json.loads((first / "coordinator/manifest.json").read_text())
            b = json.loads((second / "coordinator/manifest.json").read_text())
            self.assertEqual(a, b)
            for matrix, closure in (("E01", "E03"), ("E04", "E02")):
                with (zipfile.ZipFile(first / "contestants" / f"{matrix}.zip") as x,
                      zipfile.ZipFile(first / "contestants" / f"{closure}.zip") as y):
                    self.assertEqual(x.namelist(), y.namelist())
                    self.assertFalse(any("oracle" in p or "manifest" in p for p in x.namelist()))
                    for path in x.namelist():
                        if path == "RUN.md":
                            self.assertEqual(y.read(path), x.read(path) + b"\n" + CLOSURE.encode() + b"\n")
                        else:
                            self.assertEqual(x.read(path), y.read(path))

if __name__ == "__main__":
    unittest.main()
