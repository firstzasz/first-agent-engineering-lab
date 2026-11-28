import json
from pathlib import Path
import tempfile
import unittest

from prepare import ORDER
from score import DECISIONS, screen


class ScreenTests(unittest.TestCase):
    def test_progression_and_invalid_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(screen(root)["status"], "inconclusive")
            for run, scenario, arm in ORDER:
                folder = root / run
                folder.mkdir()
                trace = {"valid": True, "scored_decisions": sorted(DECISIONS[scenario])[:1 if arm == "G0" else 2],
                         "operator_exchanges": 1}
                data = {"summary": {"run": run, "scenario": scenario, "public_exit": 0,
                                    "evaluator_exit": 0, "evaluator_result_created": True},
                        "transfer": {"scenario": f"{scenario}-v0", "passed": True},
                        "elicitation": trace}
                for name, payload in data.items():
                    (folder / f"{name}.json").write_text(json.dumps(payload))
            self.assertEqual(screen(root)["status"], "replication_candidate")
            record = root / "A03" / "elicitation.json"
            trace = json.loads(record.read_text())
            trace["scored_decisions"] = trace["scored_decisions"][:1]
            record.write_text(json.dumps(trace))
            self.assertEqual(screen(root)["status"], "stop")
            trace["valid"] = False
            record.write_text(json.dumps(trace))
            self.assertEqual(screen(root)["status"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
