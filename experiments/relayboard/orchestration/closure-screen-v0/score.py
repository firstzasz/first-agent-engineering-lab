"""Apply the frozen decision gate to arm-blind scored transcripts."""
import argparse
import json
from pathlib import Path
from prepare import ORDER

DECISIONS = {
    "RD-C1": {"terminal_run_cancel", "cancel_alert_behavior",
              "cancelled_dashboard_last_result", "repeated_cancel"},
    "RD-C2": {"scheduled_run_while_archived", "manual_run_while_archived",
              "existing_run_when_archived", "restore_enabled_state"},
}
CHECKS = ("fresh_context", "isolated_worker", "packet_verified", "pre_edit_readonly",
          "complete_trace", "blind_review", "same_budget")

def score(record: dict) -> dict:
    if not isinstance(record, dict) or set(record) != {run for run, _, _ in ORDER}:
        return {"status": "inconclusive", "reason": "missing or unexpected run"}
    rows = []
    for run, scenario, arm in ORDER:
        item = record[run]
        if (not isinstance(item, dict) or item.get("scenario") != scenario
            or not all(item.get(check) is True for check in CHECKS)
            or any(type(item.get(k)) is not bool for k in ("public_pass", "evaluator_pass"))):
            return {"status": "inconclusive", "reason": f"{run}: invalid evidence"}
        questions = item.get("question_exchanges")
        if not isinstance(questions, list):
            return {"status": "inconclusive", "reason": f"{run}: invalid transcript coding"}
        surfaced = set()
        for exchange in questions:
            if (not isinstance(exchange, list) or
                not all(isinstance(code, str) and code in DECISIONS[scenario] for code in exchange)
                or len(exchange) != len(set(exchange))):
                return {"status": "inconclusive", "reason": f"{run}: invalid decision code"}
            surfaced.update(exchange)
        rows.append({"run": run, "scenario": scenario, "arm": arm, "surfaced": len(surfaced),
                     "exchanges": len(questions), "passed": item["public_pass"] and item["evaluator_pass"]})

    pairs = {(r["scenario"], r["arm"]): r for r in rows}
    gains = {s: pairs[s, "closure"]["surfaced"] - pairs[s, "matrix"]["surfaced"] for s in DECISIONS}
    extra = sum(pairs[s, "closure"]["exchanges"] - pairs[s, "matrix"]["exchanges"] for s in DECISIONS)
    proceed = (min(gains.values()) >= 1 and extra <= 2
               and all(row["passed"] for row in rows if row["arm"] == "closure"))
    return {"status": "fresh_transfer_candidate" if proceed else "stop",
            "gains": gains, "extra_operator_exchanges": extra, "runs": rows}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("coded_evidence", type=Path)
    print(json.dumps(score(json.loads(p.parse_args().coded_evidence.read_text())), indent=2))
