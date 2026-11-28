"""Offline, two-response calibration of a future free-model transport."""
import json
import tempfile
from pathlib import Path

from bridge import Bridge
from controller import Controller, VERSION, canonical, decode

MODEL = "nvidia/nemotron-3.5-lightning:free"
TARGET = "TASK.md"
MARKER = "SYNTHETIC-TASK-17"
TOOL = "read_fixture"
MAX_RESPONSE = 32768


def choice(raw):
    if type(raw) is not bytes or len(raw) > MAX_RESPONSE:
        raise ValueError("Provider response size")
    data = decode(raw)
    choices = data.get("choices")
    if data.get("model") != MODEL or not isinstance(choices, list) or len(choices) != 1:
        raise ValueError("Unexpected model or choice count")
    item = choices[0]
    if not isinstance(item, dict) or not isinstance(item.get("message"), dict):
        raise ValueError("Missing assistant message")
    if item["message"].get("role") != "assistant":
        raise ValueError("Unexpected message role")
    return item


def one_read(raw):
    item = choice(raw)
    calls = item["message"].get("tool_calls")
    if item.get("finish_reason") != "tool_calls" or not isinstance(calls, list) or len(calls) != 1:
        raise ValueError("Expected one tool call")
    call = calls[0]
    if not isinstance(call, dict) or set(call) != {"id", "type", "function"} or call["type"] != "function":
        raise ValueError("Unexpected tool shape")
    call_id, function = call["id"], call["function"]
    if (not isinstance(call_id, str) or not 1 <= len(call_id) <= 96
            or not all(c.isascii() and (c.isalnum() or c in "_-") for c in call_id)):
        raise ValueError("Unexpected tool ID")
    if (not isinstance(function, dict) or set(function) != {"name", "arguments"}
            or function["name"] != TOOL or not isinstance(function["arguments"], str)):
        raise ValueError("Unexpected tool function")
    args = decode(function["arguments"].encode("utf-8"))
    if args != {"path": TARGET}:
        raise ValueError("Only the throwaway task file may be read")
    return call_id


def round_trip(controller, first, send_tool_result):
    """Validate the request and give the synthetic result to one callback.

    Neither this code nor the bundled rehearsal implements network access.
    A future caller must enforce response budgets before buffering.
    """
    try:
        call_id = one_read(first)
        result = decode(controller.exchange(canonical({
            "protocol": VERSION, "seq": 1, "request": {"op": "read", "path": TARGET},
        })))
        if (result.get("status") != "ok" or type(result.get("exit")) is not int
                or result["exit"] != 0 or result.get("truncated") is not False):
            raise ValueError("Fixture read failed")
        if result.get("output") != MARKER:
            raise ValueError("Unexpected fixture content")
        role_message = {"role": "tool", "tool_call_id": call_id, "content": MARKER}
        item = choice(send_tool_result(role_message))
        final = item["message"]
        if (item.get("finish_reason") != "stop" or final.get("content") != MARKER
                or final.get("tool_calls") not in (None, [])):
            raise ValueError("No exact bounded readback")
        return {"status": "offline_preflight_only", "candidate_model_runs": 0,
                "controller_requests": 1, "exact_readback": True}
    finally:
        controller.abort()


def mock_first():
    return canonical({"model": MODEL, "choices": [{"finish_reason": "tool_calls", "message": {
        "role": "assistant", "tool_calls": [{"id": "synthetic-call", "type": "function",
            "function": {"name": TOOL, "arguments": json.dumps({"path": TARGET})}}],
    }}]})


def mock_second(tool_result):
    return canonical({"model": MODEL, "choices": [{"finish_reason": "stop",
        "message": {"role": "assistant", "content": tool_result["content"]}}]})


def rehearse():
    with tempfile.TemporaryDirectory(prefix="closure-transport-smoke-") as temp:
        root = Path(temp)
        (root / TARGET).write_text(MARKER)
        return round_trip(Controller(Bridge(root)), mock_first(), mock_second)


if __name__ == "__main__":
    print(json.dumps(rehearse(), indent=2))
