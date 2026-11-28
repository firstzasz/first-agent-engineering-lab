"""Bounded contestant-facing operations; model transport and approval stay outside."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from isolate import run

PYTHON = "/usr/bin/python3"
MAX_SOURCE_BYTES = 32768
MAX_OUTPUT_BYTES = 16384
MAX_REQUESTS = 60
READ_FILES = re.compile(r"(?:[A-Z_]+\.md|pyproject\.toml|(?:relayboard|tests)/[a-z_]+\.py)\Z")
WRITE_FILES = re.compile(r"relayboard/[a-z_]+\.py\Z")
# Worker snippets are fixed controller code. Request data only enters via argv.
READ = """from pathlib import Path
import sys
p = Path(sys.argv[1])
if p.is_symlink() or p.resolve() != Path('/packet') / p or not p.is_file():
    raise SystemExit(2)
with p.open('rb') as f:
    sys.stdout.buffer.write(f.read(32769))
"""
LIST = """from pathlib import Path
import json
import re
pattern = re.compile(__import__('sys').argv[1])
print(json.dumps(sorted(str(p) for p in Path('.').rglob('*')
    if pattern.fullmatch(str(p)) and p.is_file() and not p.is_symlink()
    and p.resolve() == Path('/packet') / p)))
"""
WRITE = """from pathlib import Path
import sys
p = Path(sys.argv[1])
if p.is_symlink() or p.resolve() != Path('/packet') / p or not p.is_file():
    raise SystemExit(2)
p.write_bytes(sys.argv[2].encode('utf-8'))
"""


class Bridge:
    """One instance per packet. Only the coordinator can approve or close it."""

    def __init__(self, work: Path, max_requests: int = MAX_REQUESTS):
        if type(max_requests) is not int or not 1 <= max_requests <= MAX_REQUESTS:
            raise ValueError("Invalid request cap")
        self.__work = work
        self.__phase = "questions"
        self.__max_requests = max_requests
        self.__trace: list[dict] = []
        self.__requests = 0
        self.__question_turns = 0
        self.__ready = False

    @property
    def trace(self) -> tuple[dict, ...]:
        return tuple(dict(event) for event in self.__trace)

    @property
    def phase(self) -> str:
        return self.__phase

    def approve(self):
        if self.__phase != "questions" or not self.__ready:
            raise RuntimeError("Wait for contestant readiness before approval")
        self.__phase = "implementation"
        self.__trace.append({"event": "approved"})

    def close(self):
        if self.__phase != "closed":
            self.__phase = "closed"
            self.__trace.append({"event": "closed"})

    def record_answer(self, answer: str):
        """The controller records exactly one frozen answer batch per question event."""
        if self.__phase != "questions" or not self.__trace or self.__trace[-1]["event"] != "question":
            raise RuntimeError("Not awaiting an operator reply")
        if not isinstance(answer, str) or not answer.strip() or len(answer.encode("utf-8")) > MAX_OUTPUT_BYTES:
            raise ValueError("Invalid answer")
        self.__trace.append({"event": "answer", "text": answer})

    def request(self, message: dict) -> dict:
        if self.__phase not in ("questions", "implementation"):
            return {"status": "denied", "reason": "closed"}
        if self.__requests >= self.__max_requests:
            self.close()
            return {"status": "denied", "reason": "budget_exhausted"}
        self.__requests += 1
        if self.__phase == "questions" and self.__trace and self.__trace[-1]["event"] == "question":
            return {"status": "denied", "reason": "answer_pending"}
        if not isinstance(message, dict) or not isinstance(message.get("op"), str):
            return self._reject("invalid_request")
        op = message["op"]
        fields = {
            "list": {"op"}, "read": {"op", "path"},
            "question": {"op", "text"}, "ready": {"op"},
            "write": {"op", "path", "text"}, "test": {"op"},
        }
        if op not in fields or set(message) != fields[op]:
            return self._reject("unknown_operation_or_fields")
        if op == "question":
            if self.__phase != "questions":
                return self._reject("question_phase_closed")
            body = message["text"]
            if not isinstance(body, str) or not body.strip() or len(body.encode("utf-8")) > MAX_OUTPUT_BYTES:
                return self._reject("invalid_question")
            self.__ready = False
            self.__question_turns += 1
            self.__trace.append({"event": "question", "text": body})
            return {"status": "awaiting_operator"}
        if op == "ready":
            if self.__phase != "questions":
                return self._reject("question_phase_closed")
            self.__ready = True
            self.__trace.append({"event": "ready", "question_turns": self.__question_turns})
            return {"status": "awaiting_approval"}
        if op == "write" and self.__phase != "implementation":
            return self._reject("write_before_approval", fatal=True)
        if op == "test" and self.__phase != "implementation":
            return self._reject("test_before_approval")
        if op == "read" or op == "write":
            path = message["path"]
            pattern = READ_FILES if op == "read" else WRITE_FILES
            if not isinstance(path, str) or not pattern.fullmatch(path):
                return self._reject("path_out_of_scope")
            if op == "write":
                body = message["text"]
                if not isinstance(body, str) or "\x00" in body or len(body.encode("utf-8")) > MAX_SOURCE_BYTES:
                    return self._reject("invalid_source")
                return self._worker(op, [PYTHON, "-c", WRITE, path, body], path=path, writable=True)
            return self._worker(op, [PYTHON, "-c", READ, path], path=path)
        if op == "list":
            return self._worker(op, [PYTHON, "-c", LIST, READ_FILES.pattern])
        return self._worker(op, [PYTHON, "-m", "unittest", "discover", "-s", "tests", "-v"])

    def _reject(self, reason: str, fatal: bool = False) -> dict:
        self.__trace.append({"event": "denied", "reason": reason})
        if fatal:
            self.close()
        return {"status": "denied", "reason": reason}

    def _worker(self, op: str, argv: list[str], *, path: str | None = None, writable: bool = False) -> dict:
        try:
            result = run(self.__work, argv, writable=writable, timeout=20, max_capture=65536)
        except (OSError, ValueError, RuntimeError) as exc:
            self.close()
            return {"status": "worker_error", "reason": type(exc).__name__}
        except subprocess.TimeoutExpired:
            self.close()
            return {"status": "worker_error", "reason": "timeout"}
        if result.returncode not in ((0, 1) if op == "test" else (0, 2)):
            self.close()
            return {"status": "worker_error", "reason": "unexpected_worker_exit"}
        if op == "read" and len(result.stdout.encode("utf-8")) > MAX_SOURCE_BYTES:
            return self._reject("source_too_large")
        self.__trace.append({"event": "worker", "op": op, "path": path, "exit": result.returncode})
        limit = MAX_SOURCE_BYTES if op == "read" else MAX_OUTPUT_BYTES
        payload = (result.stdout + result.stderr).encode("utf-8")
        if op == "list" and result.returncode == 0:
            return {"status": "ok", "files": json.loads(result.stdout)}
        return {"status": "ok", "exit": result.returncode,
                "output": payload[:limit].decode("utf-8", "ignore"), "truncated": len(payload) > limit}
