"""Drive the bounded bridge with a fixed simulator, not an LLM."""

import argparse
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from bridge import Bridge
from controller import VERSION, Controller, blinded_questions, canonical, digest
from evaluation_receipt import file_hash, file_inventory, record, replay_inventory
from isolate import run
from prepare import build, stage1
from rehearse import evaluate, snapshot

QUESTION = "Synthetic smoke-test question; not scored."
ANSWER = "Synthetic smoke-test reply; not evidence of elicitation."


def rehearse_bridge(*, framed=False, receipts=False):
    if receipts and not framed:
        raise ValueError("Receipts require the framed controller")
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
            initial = file_inventory(packet) if receipts else snapshot(packet)
            actual_archive = file_hash((base / f"packets/contestants/{label}.zip").read_bytes())
            if actual_archive != row["sha256"]:
                raise RuntimeError("Packet archive digest mismatch")
            bridge = Bridge(packet)
            control = Controller(bridge) if framed else None
            seq = 0

            def request(action):
                nonlocal seq
                if control is None:
                    return bridge.request(action)
                seq += 1
                return json.loads(control.exchange(canonical({"protocol": VERSION, "seq": seq,
                                                               "request": action})))

            files = request({"op": "list"})["files"]
            assert sorted(initial) == files
            assert "isolat" not in "".join(files) and not any("oracle" in p for p in files)
            sentinel = base / f"{label}-outside.txt"
            sentinel.write_text("synthetic outside marker")
            (packet / "EXTERNAL.md").symlink_to(sentinel)
            try:
                denied = request({"op": "read", "path": "EXTERNAL.md"})
                assert denied.get("exit") == 2 and "synthetic outside marker" not in denied.get("output", "")
            finally:
                (packet / "EXTERNAL.md").unlink()
            assert request({"op": "read", "path": "TASK.md"})["exit"] == 0
            assert request({"op": "question", "text": QUESTION})["status"] == "awaiting_operator"
            assert request({"op": "ready"})["reason"] == "answer_pending"
            (control.respond if control else bridge.record_answer)(ANSWER)
            assert request({"op": "ready"})["status"] == "awaiting_approval"
            assert snapshot(packet) == initial
            (control.approve if control else bridge.approve)()
            assert request({"op": "test"})["exit"] == 1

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
                assert request({"op": "write", "path": path,
                                       "text": (reference / path).read_text()})["exit"] == 0
            assert request({"op": "test"})["exit"] == 0
            if control:
                assert request({"op":"finish"})["status"] == "finished_pending_evaluation"
                seal = control.seal()
                blinded = blinded_questions(seal, "opaque-" + str(len(rows) + 1))
                assert [item["text"] for item in blinded["questions"]] == [QUESTION]
                assert "Synthetic smoke-test reply" not in json.dumps(blinded)
                assert control.seal() == seal
            else:
                bridge.close()
            assert request({"op": "test"})["reason"] == "closed"
            assert snapshot(packet) == snapshot(reference)
            observed = {}
            if receipts:
                trusted_tail = json.loads(seal)["tail"]
                candidate = replay_inventory(initial, seal, trusted_tail)
                if file_inventory(packet) != candidate:
                    raise ValueError("Candidate inventory does not match accepted writes")

            def inspect_copy(target):
                observed.update(file_inventory(target))
                if observed != candidate:
                    raise ValueError("Evaluator input is not the same candidate")

            evaluated = evaluate(packet, scenario, design, base / f"{label}-evaluator",
                                 inspect_copy=inspect_copy if receipts else None)
            assert evaluated["oracle"]["passed"] and evaluated["public_exit"] == evaluated["evaluator_exit"] == 0
            rows.append({"run": label, "scenario": scenario, "packet_sha256": row["sha256"],
                         "before_approval_unchanged": True, "external_symlink_unreadable": True,
                         "closed_worker_denied": True, "reference_evaluator_pass": True,
                         "replaced_source_files": len(modified), "trace_events": len(bridge.trace)})
            if control:
                rows[-1]["sealed_transcript_tail"] = json.loads(seal)["tail"]
                rows[-1]["blinded_questions"] = len(blinded["questions"])
            if receipts:
                receipt = record(label, actual_archive, seal, trusted_tail, initial,
                                 file_inventory(packet), observed,
                                 file_hash((design / "harness/evaluate_transfer.py").read_bytes()), evaluated)
                rows[-1]["evaluation_receipt"] = receipt
                rows[-1]["evaluation_receipt_sha256"] = digest(receipt)
    status = "framed_simulator_only" if framed else "fixed_simulator_only"
    return {"status": "synthetic_evaluation_receipts" if receipts else status,
            "model_runs": 0, "rows": rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--framed", action="store_true")
    p.add_argument("--receipts", action="store_true", help="record synthetic evaluation bindings")
    args = p.parse_args()
    print(json.dumps(rehearse_bridge(framed=args.framed or args.receipts, receipts=args.receipts), indent=2))
