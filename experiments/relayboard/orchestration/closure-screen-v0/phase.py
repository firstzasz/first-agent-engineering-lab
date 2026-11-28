"""Coordinator-owned command-worker phase gate; no model transport."""
from dataclasses import dataclass, field
from pathlib import Path
from isolate import run

@dataclass
class PacketSession:
    work: Path
    phase: str = field(default="questions", init=False)

    def command(self, argv: list[str], *, timeout: int = 60):
        if self.phase not in ("questions", "implementation"):
            raise RuntimeError("Worker is not open")
        return run(self.work, argv, writable=self.phase == "implementation", timeout=timeout)

    def approve(self):
        if self.phase != "questions":
            raise RuntimeError("Only the question phase can advance to implementation")
        self.phase = "implementation"

    def close(self):
        self.phase = "closed"
