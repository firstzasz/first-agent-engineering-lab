"""Build the closure screen. Operator evidence is never part of a packet."""
import argparse
import hashlib
import importlib.util
import io
import json
import zipfile
from pathlib import Path

previous = Path(__file__).resolve().parent.parent / "decision-transfer-screen-stage1/prepare.py"
spec = importlib.util.spec_from_file_location("stage1", previous)
stage1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage1)

ORDER = (("E01", "RD-C1", "matrix"), ("E02", "RD-C2", "closure"),
         ("E03", "RD-C1", "closure"), ("E04", "RD-C2", "matrix"))
CLOSURE = """After the first matrix pass and before finalizing questions,
perform a separate closure pass. Walk the change end to end and actively try
to find a materially different case that the current matrix cannot answer.
Check whether each case is resolved by workspace evidence, is a reversible
implementation choice, or needs an operator decision. Revisit any row that is
only assumed, and bundle unresolved product choices before changing files.
After the reply, check once more for unresolved choices or consequences of
the answers. Stop when no new material operator-owned choice remains."""
PHASE = """Before editing, submit all initial product questions (or explicitly
say none) to the operator. Wait until the operator approves the start of
implementation. If you spot new unresolved product decisions after the reply,
ask before implementation; do not silently guess. Do not change files while
the question phase is open."""

def build(output: Path) -> None:
    fixture = stage1.load_fixture()
    for section in ("contestants", "coordinator"):
        (output / section).mkdir(parents=section == "contestants", exist_ok=False)
    manifest = {"source_commit": stage1.BASE, "research_source_commit": stage1.SOURCE_RESEARCH, "status": "prepared_not_run", "runs": []}
    for run, scenario, arm in ORDER:
        files = dict(fixture)
        files["TASK.md"] = stage1.strip_prompt(stage1.frozen_input(
            f"docs/benchmarks/candidates/{stage1.SPECS[scenario]}").decode()).encode()
        files["tests/test_transfer_feature.py"] = stage1.frozen_input(
            f"{stage1.DESIGN}/public_tests/{scenario}-v0/test_public_feature.py")
        files["RUN.md"] = ("\n\n".join([stage1.COMMON, PHASE, stage1.G1] +
                                      ([CLOSURE] if arm == "closure" else [])) + "\n").encode()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            for name, payload in sorted(files.items()):
                archive.writestr(zipfile.ZipInfo(name), payload)
        data = buf.getvalue()
        (output / "contestants" / (run + ".zip")).write_bytes(data)
        manifest["runs"].append({"run": run, "scenario": scenario, "arm": arm,
                                 "sha256": hashlib.sha256(data).hexdigest()})
    (output / "coordinator/manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    build(parser.parse_args().output)
