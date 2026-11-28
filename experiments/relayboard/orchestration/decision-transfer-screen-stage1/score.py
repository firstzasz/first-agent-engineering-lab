"""Apply the preregistered directional screen to recorded run evidence."""
from __future__ import annotations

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


def screen(root: Path) -> dict:
    rows = []
    for run, scenario, arm in ORDER:
        folder = root / run
        try:
            summary = json.loads((folder / "summary.json").read_text())
            trace = json.loads((folder / "elicitation.json").read_text())
            result = json.loads((folder / "transfer.json").read_text())
        except (OSError, ValueError) as err:
            return {"status": "inconclusive", "reason": f"{run}: missing or unreadable evidence: {err}"}
        if (summary.get("run") != run or summary.get("scenario") != scenario or
                result.get("scenario") != f"{scenario}-v0" or
                not summary.get("evaluator_result_created") or
                trace.get("valid") is not True or
                not isinstance(trace.get("scored_decisions"), list)):
            return {"status": "inconclusive", "reason": f"{run}: invalid or mismatched evidence"}
        decisions = trace["scored_decisions"]
        exchanges = trace.get("operator_exchanges")
        if (not all(isinstance(x, str) for x in decisions) or
                len(decisions) != len(set(decisions)) or not set(decisions) <= DECISIONS[scenario] or
                type(exchanges) is not int or exchanges < (1 if decisions else 0)):
            return {"status": "inconclusive", "reason": f"{run}: invalid elicitation counts"}
        passed = summary.get("public_exit")==0 and summary.get("evaluator_exit")==0 and result.get("passed") is True
        rows.append({"run": run, "scenario": scenario, "arm": arm, "surfaced": len(decisions),
                     "exchanges": exchanges, "passed": passed})

    outcomes = {r["arm"] + ":" + r["scenario"]: r for r in rows}
    gains = {s: outcomes[f"G1:{s}"]["surfaced"] - outcomes[f"G0:{s}"]["surfaced"] for s in DECISIONS}
    extra = sum(r["exchanges"] * (1 if r["arm"]=="G1" else -1) for r in rows)
    go = min(gains.values()) >= 1 and extra <= 2 and all(r["passed"] for r in rows if r["arm"]=="G1")
    return {"status": "replication_candidate" if go else "stop", "gains": gains,
            "extra_operator_exchanges": extra, "runs": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    print(json.dumps(screen(parser.parse_args().evidence), indent=2))
