"""Transport-neutral, fail-closed single-packet controller for EXP-0018."""
from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any

from bridge import Bridge

VERSION = "first-closure-v1"
MAX_FRAME = 65536
GENESIS = "0" * 64


def canonical(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False).encode("ascii")


def digest(value: Any) -> str:
    return hashlib.sha256(canonical(value)).hexdigest()


def unique(pairs):
    answer = {}
    for key, value in pairs:
        if key in answer:
            raise ValueError("duplicate key")
        answer[key] = value
    return answer


def bad_constant(_):
    raise ValueError("invalid numeric constant")


def decode(frame: bytes) -> dict:
    if type(frame) is not bytes or len(frame) > MAX_FRAME:
        raise ValueError("invalid frame size")
    obj = json.loads(frame.decode("utf-8"), object_pairs_hook=unique,
                     parse_constant=bad_constant)
    if not isinstance(obj, dict):
        raise ValueError("expected a frame object")
    # Reject escaped lone surrogates rather than crashing the worker bridge.
    json.dumps(obj, ensure_ascii=False, allow_nan=False).encode("utf-8")
    return obj


class Controller:
    """Model entrypoint is exchange(); other public methods are operator-only."""

    def __init__(self, bridge: Bridge):
        self._bridge = bridge
        self._records: list[dict] = []
        self._next = 1
        self._last_in = None
        self._last_out = None
        self._disposition = None

    def _record(self, role, body):
        prev = self._records[-1]["sha256"] if self._records else GENESIS
        rec = {"index": len(self._records) + 1, "role": role, "payload": body, "previous": prev}
        self._records.append({**rec, "sha256": digest(rec)})

    def _close(self, reason):
        if self._disposition is None:
            self._bridge.close()
            self._disposition = reason
            self._record("controller", {"event": "closed", "reason": reason})

    def abort(self):
        self._close("operator_abort")

    def respond(self, frozen_reply: str):
        if self._disposition is not None:
            raise RuntimeError("Run is closed")
        self._bridge.record_answer(frozen_reply)
        self._record("operator", {"event": "answer", "text": frozen_reply})
        return {"event": "operator_answer", "text": frozen_reply}

    def approve(self):
        if self._disposition is not None:
            raise RuntimeError("Run is closed")
        self._bridge.approve()
        self._record("operator", {"event": "approve"})
        return {"event": "implementation_approved"}

    def exchange(self, frame: bytes) -> bytes:
        if self._last_out is not None and frame == self._last_in:
            return self._last_out
        if self._disposition is not None:
            return canonical({"status": "denied", "reason": "closed"})
        try:
            data = decode(frame)
            if (set(data) != {"protocol", "seq", "request"} or data["protocol"] != VERSION
                or type(data["seq"]) is not int or data["seq"] != self._next
                or not isinstance(data["request"], dict)):
                raise ValueError("invalid envelope or sequence")
        except (ValueError, RecursionError):
            self._close("invalid_model_frame")
            return canonical({"status": "denied", "reason": "invalid_model_frame"})
        request = data["request"]
        self._record("model", data)
        if request == {"op": "finish"}:
            if self._bridge.phase != "implementation":
                self._close("finished_before_approval")
                result = {"status": "denied", "reason": "finished_before_approval"}
            else:
                result = {"status": "finished_pending_evaluation"}
        else:
            result = self._bridge.request(request)
        self._record("result", result)
        if result["status"] == "finished_pending_evaluation":
            self._close("finished")
        elif self._bridge.phase == "closed":
            self._close("bridge_closed")
        self._last_in = frame
        self._last_out = canonical({"seq": self._next, **result})
        self._next += 1
        return self._last_out

    def seal(self) -> bytes:
        if self._disposition is None:
            raise RuntimeError("Close the model bridge before exporting evidence")
        return canonical({"protocol": VERSION, "disposition": self._disposition,
                          "tail": self._records[-1]["sha256"], "records": self._records})


def blinded_questions(seal: bytes, reviewer_run_label: str) -> dict:
    """Export only pre-approval question text. Label must not encode the arm."""
    if not isinstance(reviewer_run_label, str) or not reviewer_run_label.strip():
        raise ValueError("Provide an opaque reviewer label")
    data = json.loads(seal, object_pairs_hook=unique)
    if data.get("protocol") != VERSION or data.get("disposition") != "finished":
        raise ValueError("Only valid closed transcripts are eligible")
    prev = GENESIS
    questions = []
    approved = False
    previous_request = None
    for i, entry in enumerate(data["records"], 1):
        record = {k: entry[k] for k in ("index", "role", "payload", "previous")}
        actual = digest(record)
        if record["index"] != i or record["previous"] != prev or not hmac.compare_digest(entry["sha256"], actual):
            raise ValueError("Transcript integrity check failed")
        prev = actual
        if entry["role"] == "operator" and entry["payload"].get("event") == "approve":
            if approved:
                raise ValueError("Repeated approval")
            approved = True
        if entry["role"] == "model":
            previous_request = entry["payload"]["request"]
        if entry["role"] == "result" and entry["payload"].get("status") == "awaiting_operator":
            if approved or not previous_request or previous_request.get("op") != "question":
                raise ValueError("Unexpected question receipt")
            questions.append({"index": i - 1, "text": previous_request["text"]})
        if entry["role"] != "model":
            previous_request = None
    if not approved or not hmac.compare_digest(data["tail"], prev):
        raise ValueError("Incomplete transcript")
    if data["records"][-1]["payload"] != {"event": "closed", "reason": "finished"}:
        raise ValueError("Incomplete disposition")
    return {"label": reviewer_run_label, "questions": questions}
