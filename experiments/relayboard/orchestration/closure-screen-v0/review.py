"""Check a blinded coding handoff against closed transcripts (EXP-0018)."""

import json
import re

from controller import blinded_questions, digest, unique
from prepare import ORDER
from score import DECISIONS

SCENARIOS = {run: scenario for run, scenario, _ in ORDER}
LABEL = re.compile(r"[0-9a-f]{32}")


def packet(seal, label, scenario):
    """Coordinator export: neutral numbering, no run ID, arm, or answers.

    The coordinator must quarantine self-disclosing raw question text before
    releasing the packet. Do not silently redact or drop exchanges.
    """
    if not isinstance(label, str) or not LABEL.fullmatch(label) or scenario not in DECISIONS:
        raise ValueError("Invalid reviewer label or scenario")
    questions = blinded_questions(seal, label)["questions"]
    return {
        "label": label, "scenario": scenario,
        "exchanges": [
            {"exchange": i, "text": item["text"]}
            for i, item in enumerate(questions, 1)
        ],
    }


def freeze_coding(export, rows):
    """Reviewer-side commitment, to be retained independently before unblinding."""
    exchanges = export["exchanges"]
    if not isinstance(rows, list) or len(rows) != len(exchanges):
        raise ValueError("Code every question exchange, including zero-decision questions")
    allowed = DECISIONS[export["scenario"]]
    for row, item in zip(rows, exchanges):
        if (not isinstance(row, dict) or set(row) != {"exchange", "decisions"}
                or type(row["exchange"]) is not int or row["exchange"] != item["exchange"]
                or not isinstance(row["decisions"], list)):
            raise ValueError("Unexpected exchange ID or coding schema")
        seen = set()
        for entry in row["decisions"]:
            if not isinstance(entry, dict) or set(entry) != {"code", "start", "end"}:
                raise ValueError("Expected a decision code and evidence span")
            code, start, end = entry["code"], entry["start"], entry["end"]
            question = item["text"]
            if not isinstance(code, str) or code not in allowed or code in seen:
                raise ValueError("Invalid or duplicate decision for this scenario")
            if (type(start) is not int or type(end) is not int
                    or not 0 <= start < end <= len(question) or not question[start:end].strip()):
                raise ValueError("Invalid evidence span")
            seen.add(code)
    # Offsets are Python Unicode code point offsets, not bytes.
    return digest({"schema": "first-closure-review-v1", "export": digest(export), "coding": rows})


def verify_handoff(seals, trusted_tails, labels, reviews, retained_digests):
    """Coordinator-only after lock. Returns coding, not score eligibility.

    Digests must come from the reviewer via an independently retained channel,
    not from the reviews being verified here. Hash equality does not prove
    independence, timing, semantics, or authenticity of the underlying run.
    """
    if any(set(part) != set(SCENARIOS) for part in (seals, trusted_tails, labels)):
        raise ValueError("Incomplete or unexpected run mapping")
    opaque = set(labels.values())
    if len(opaque) != len(labels) or set(reviews) != opaque or set(retained_digests) != opaque:
        raise ValueError("Missing, duplicate, or unexpected reviewer label")
    tails = {run: json.loads(seal, object_pairs_hook=unique)["tail"] for run, seal in seals.items()}
    if len(set(tails.values())) != len(SCENARIOS):
        raise ValueError("Reused transcript")
    if tails != trusted_tails:
        raise ValueError("Transcript does not match the trusted controller tail")
    result = {}
    for run, scenario in SCENARIOS.items():
        label = labels[run]
        export = packet(seals[run], label, scenario)
        rows = reviews[label]
        if freeze_coding(export, rows) != retained_digests[label]:
            raise ValueError("Review does not match the retained commitment")
        result[run] = [[entry["code"] for entry in row["decisions"]] for row in rows]
    return result
