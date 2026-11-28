"""Exercise sealed packet, question and evaluation phases without a model."""
import hashlib
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

from isolate import run, self_check
from prepare import build, stage1
from phase import PacketSession

PYTHON = "/usr/bin/python3"
FAILURE = {"RD-C1": "cancel_interface_or_status", "RD-C2": "archive_interface_missing"}

def snapshot(work: Path) -> dict:
    return {str(p.relative_to(work)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(work.rglob("*")) if p.is_file()}

def evaluate(worker: Path, scenario: str, repo_design: Path, target: Path, *, inspect_copy=None) -> dict:
    shutil.copytree(worker, target)
    if inspect_copy is not None:
        inspect_copy(target)
    evaluator_source = repo_design / "harness/evaluate_transfer.py"
    shutil.copyfile(evaluator_source, target / "_trusted_eval.py")
    if (target / "_trusted_eval.py").read_bytes() != evaluator_source.read_bytes():
        raise RuntimeError("Evaluator source copy mismatch")
    public = run(target, [PYTHON, "-m", "unittest", "discover", "-s", "tests", "-v"])
    evaluated = run(target, [PYTHON, "_trusted_eval.py", "--scenario", scenario + "-v0",
                             "--workspace", "/packet"])
    outcome = json.loads(evaluated.stdout)
    if public.returncode not in (0, 1) or evaluated.returncode not in (0, 1):
        raise RuntimeError(public.stderr + evaluated.stderr)
    if public.returncode == 1 and "test_transfer_feature" not in public.stderr:
        raise RuntimeError("Public tests did not reach the feature: " + public.stderr)
    return {"public_exit": public.returncode, "evaluator_exit": evaluated.returncode,
            "oracle": outcome}

def rehearse() -> dict:
    boundary = self_check()
    if not boundary["passed"]:
        raise RuntimeError("Isolation failed: " + repr(boundary))
    with tempfile.TemporaryDirectory(prefix="closure-preflight-") as temp:
        base = Path(temp)
        build(base / "packets")
        manifest = json.loads((base / "packets/coordinator/manifest.json").read_text())
        repo_design = stage1.ROOT / stage1.DESIGN
        rows = []
        for row in manifest["runs"]:
            name, scenario = row["run"], row["scenario"]
            archive = base / "packets/contestants" / (name + ".zip")
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            if digest != row["sha256"]:
                raise RuntimeError("Packet checksum failed")
            work = base / name
            with zipfile.ZipFile(archive) as payload:
                payload.extractall(work)  # this rehearsal uses only original generated ZIPs
            before = snapshot(work)
            session = PacketSession(work)
            rejected = session.command([PYTHON, "-c",
                "from pathlib import Path; Path('TASK.md').write_text('no')"])
            if not rejected.returncode or "Read-only file system" not in rejected.stderr or snapshot(work) != before:
                raise RuntimeError("Question phase write control failed")
            red = evaluate(work, scenario, repo_design, base / (name + "-red"))
            if (red["public_exit"], red["evaluator_exit"], red["oracle"]["failures"]) != (
                    1, 1, [FAILURE[scenario]]):
                raise RuntimeError(f"Unexpected red baseline for {name}: {red}")
            # Replay the known-good reference implementation, not a model result.
            reference = work / "_reference_fixture.py"
            shutil.copyfile(repo_design / "reference_patches" / (scenario + "-v0.py"), reference)
            session.approve()
            applied = session.command([PYTHON, reference.name, "--workspace", "/packet"])
            session.close()
            try:
                session.command([PYTHON, "-V"])
            except RuntimeError:
                pass
            else:
                raise RuntimeError("Closed worker still accepts commands")
            reference.unlink()
            if applied.returncode or snapshot(work) == before:
                raise RuntimeError("Reference did not modify packet: " + applied.stderr)
            green = evaluate(work, scenario, repo_design, base / (name + "-green"))
            if green["public_exit"] or green["evaluator_exit"] or green["oracle"]["passed"] is not True:
                raise RuntimeError(f"Unexpected reference result for {name}: {green}")
            rows.append({"run": name, "scenario": scenario, "packet_sha256": digest,
                         "question_phase_write_denied": True, "closed_worker_refused_command": True, "base": red, "reference": green})
    return {"status": "synthetic_preflight_only", "model_runs": 0,
            "boundary": boundary, "rows": rows}

if __name__ == "__main__":
    try:
        print(json.dumps(rehearse(), indent=2))
    except (OSError, RuntimeError, ValueError) as exc:
        sys.exit(f"Preflight failed: {exc}")
