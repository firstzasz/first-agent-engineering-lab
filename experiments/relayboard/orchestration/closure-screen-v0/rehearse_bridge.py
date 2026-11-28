"""Drive the bounded bridge with a fixed simulator, not an LLM."""

import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from bridge import Bridge
from isolate import run
from prepare import build, stage1
from rehearse import evaluate, snapshot

QUESTION = "Synthetic smoke-test question; not scored."
ANSWER = "Synthetic smoke-test reply; not evidence of elicitation."


def rehearse_bridge():
    design = stage1.ROOT / stage1.DESIGN
    with tempfile.TemporaryDirectory(prefix="closure-bridge-") as tmp:
        base = Path(tmp)
        build(base / "packets")
        manifest = json.loads((base / "packets/coordinator/manifest.json").read_text())
        rows = []
        for row in manifest["runs"]:
            label, scenario = row["run"], row["scenario"]
            packet = base / label
            with zipfile.ZipFile(base / f"packets/contestants/{label}.zip") as archive:
                archive.extractall(packet)  # trusted, locally generated archive only
            initial = snapshot(packet)
            bridge = Bridge(packet)
            files = bridge.request({"op": "list"})["files"]
            assert sorted(initial) == files
            assert "isolat" not in "".join(files) and not any("oracle" in p for p in files)
            sentinel = base / f"{label}-outside.txt"
            sentinel.write_text("synthetic outside marker")
            (packet / "EXTERNAL.md").symlink_to(sentinel)
            try:
                denied = bridge.request({"op": "read", "path": "EXTERNAL.md"})
                assert denied.get("exit") == 2 and "synthetic outside marker" not in denied.get("output", "")
            finally:
                (packet / "EXTERNAL.md").unlink()
            assert bridge.request({"op": "read", "path": "TASK.md"})["exit"] == 0
            assert bridge.request({"op": "question", "text": QUESTION})["status"] == "awaiting_operator"
            assert bridge.request({"op": "ready"})["reason"] == "answer_pending"
            bridge.record_answer(ANSWER)
            assert bridge.request({"op": "ready"})["status"] == "awaiting_approval"
            assert snapshot(packet) == initial
            bridge.approve()
            assert bridge.request({"op": "test"})["exit"] == 1

            # The fixed simulator replays a trusted reference patch created
            # outside the contestant directory, in a separate worker.
            reference = base / f"{label}-reference"
            shutil.copytree(packet, reference)
            script = reference / "_reference_fixture.py"
            shutil.copyfile(design / f"reference_patches/{scenario}-v0.py", script)
            result = run(reference, ["/usr/bin/python3", script.name, "--workspace", "/packet"],
                         writable=True)
            assert result.returncode == 0, result.stderr
            script.unlink()
            modified = [p for p, sha in snapshot(reference).items() if initial.get(p) != sha]
            assert modified and all(p.startswith("relayboard/") for p in modified)
            for path in modified:
                assert bridge.request({"op": "write", "path": path,
                                       "text": (reference / path).read_text()})["exit"] == 0
            assert bridge.request({"op": "test"})["exit"] == 0
            bridge.close()
            assert bridge.request({"op": "test"})["reason"] == "closed"
            assert snapshot(packet) == snapshot(reference)
            evaluated = evaluate(packet, scenario, design, base / f"{label}-evaluator")
            assert evaluated["oracle"]["passed"] and evaluated["public_exit"] == evaluated["evaluator_exit"] == 0
            rows.append({"run": label, "scenario": scenario, "packet_sha256": row["sha256"],
                         "before_approval_unchanged": True, "external_symlink_unreadable": True,
                         "closed_worker_denied": True, "reference_evaluator_pass": True,
                         "replaced_source_files": len(modified), "trace_events": len(bridge.trace)})
    return {"status": "fixed_simulator_only", "model_runs": 0, "rows": rows}


if __name__ == "__main__":
    print(json.dumps(rehearse_bridge(), indent=2))
