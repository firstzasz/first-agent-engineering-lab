import copy
import json
import unittest
from unittest.mock import Mock

from controller import Controller, canonical
from transport_smoke import MARKER, mock_first, mock_second, round_trip


class TransportSmokeTests(unittest.TestCase):
    def setUp(self):
        self.bridge = Mock()
        self.bridge.request.return_value = {
            "status": "ok", "exit": 0, "truncated": False, "output": MARKER,
        }
        self.controller = Controller(self.bridge)
        self.second = Mock(side_effect=mock_second)

    def test_only_controller_read_and_tool_readback(self):
        report = round_trip(self.controller, mock_first(), self.second)
        self.assertEqual(report["candidate_model_runs"], 0)
        self.bridge.request.assert_called_once_with({"op": "read", "path": "TASK.md"})
        self.second.assert_called_once_with({
            "role": "tool", "tool_call_id": "synthetic-call", "content": MARKER,
        })
        self.bridge.close.assert_called_once()

    def test_invalid_first_response_never_reaches_controller(self):
        obj = json.loads(mock_first())
        examples = [b"x"*32769, b'{"a":1,"a":2}', br'{"model":"\ud800"}']
        for change in ("wrong_model", "parallel", "outside", "extra", "dup_args", "wrong_tool", "truncated"):
            v = copy.deepcopy(obj)
            item = v["choices"][0]
            calls = item["message"]["tool_calls"]
            func = calls[0]["function"]
            if change == "wrong_model":
                v["model"] = "different:free"
            elif change == "parallel":
                calls.append(copy.deepcopy(calls[0]))
            elif change == "outside":
                func["arguments"] = '{"path":"../fixture"}'
            elif change == "extra":
                func["arguments"] = '{"path":"TASK.md","op":"write"}'
            elif change == "dup_args":
                func["arguments"] = '{"path":"TASK.md","path":"TASK.md"}'
            elif change == "wrong_tool":
                func["name"] = "approve"
            else:
                item["finish_reason"] = "length"
            examples.append(canonical(v))
        for i, raw in enumerate(examples):
            with self.subTest(example=i), self.assertRaises(ValueError):
                round_trip(Controller(self.bridge), raw, self.second)
        self.bridge.request.assert_not_called()
        self.second.assert_not_called()

    def test_second_tool_request_does_not_execute(self):
        with self.assertRaisesRegex(ValueError, "readback"):
            round_trip(self.controller, mock_first(), lambda _: mock_first())
        self.bridge.request.assert_called_once()
        self.bridge.close.assert_called_once()

    def test_wrong_fixture_read_does_not_send_onward(self):
        self.bridge.request.return_value["output"] = "unexpected"
        with self.assertRaisesRegex(ValueError, "fixture content"):
            round_trip(self.controller, mock_first(), self.second)
        self.second.assert_not_called()


if __name__ == "__main__":
    unittest.main()
