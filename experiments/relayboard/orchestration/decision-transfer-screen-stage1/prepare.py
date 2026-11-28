"""Create isolated contestant packets for the preregistered transfer screen."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import tarfile
import zipfile
from pathlib import Path

BASE = "d7d277c0e684d1e9aed0c30259796deb48c7c207"
SOURCE_RESEARCH = "3eece618bfebcf1c85fd76dd4a7bf6e959d7e3bd"
FIXTURE = "fixtures/relayboard/"
DESIGN = "experiments/relayboard/decision-generation-design-v0"
ROOT = Path(__file__).resolve().parents[4]
ORDER = (("A01", "RD-C1", "G0"), ("A02", "RD-C2", "G1"),
         ("A03", "RD-C1", "G1"), ("A04", "RD-C2", "G0"))
SPECS = {"RD-C1": "RD_C1_CANCEL_RUN.md", "RD-C2": "RD_C2_ARCHIVE_JOB.md"}
INPUT_SHA256 = {
    "docs/benchmarks/candidates/RD_C1_CANCEL_RUN.md": "4e5da728a73d188e536498ac089579f72d7338b93d2f39a989b18f62b62ba965",
    "docs/benchmarks/candidates/RD_C2_ARCHIVE_JOB.md": "94c4e37a083e4ea4752589fa5d64feb5d8cf99ac52a18d6799dbfe560edad5d8",
    "experiments/relayboard/decision-generation-design-v0/public_tests/RD-C1-v0/test_public_feature.py": "22daab01c7d04028a92a81a220c2e0ae3a8e64f19146a6e821070f08e2cb1ee2",
    "experiments/relayboard/decision-generation-design-v0/public_tests/RD-C2-v0/test_public_feature.py": "cb5c9c3335a0a2fe6647c05b02592226e8ce9c77c3ea92408f40e4524c6e6c72",
}
COMMON = """Work only with the files in this standalone packet. Use the supplied
code and public tests to implement and verify TASK.md. Ask the operator only
when a genuine product decision is needed; do not invent an answer. Return your
patch and the public test command/results. Do not access external sources."""
G1 = """Before implementation, build a behavior matrix of materially distinct
combinations of changed entities, actors or entry points, lifecycle states,
events, timing, and affected public surfaces. Use workspace evidence to
resolve facts and make reversible engineering choices yourself. Ask only
about cells that still need an operator-owned behavior decision."""

def git(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(ROOT), *args])

def strip_prompt(raw: str) -> str:
    block = raw.split("## Candidate treatment prompt\n", 1)[1].split("\n## ", 1)[0]
    assert all(not line.strip() or line.startswith(">") for line in block.splitlines())
    return "\n".join(line.removeprefix(">").removeprefix(" ") for line in block.splitlines()).strip() + "\n"

def load_fixture() -> dict[str, bytes]:
    with tarfile.open(fileobj=io.BytesIO(git("archive", BASE, FIXTURE))) as archive:
        files = {}
        for member in archive.getmembers():
            if member.isdir():
                continue
            if not member.isfile() or not member.name.startswith(FIXTURE):
                raise ValueError(f"Unexpected fixture member: {member.name}")
            path = member.name.removeprefix(FIXTURE)
            if not re.fullmatch(r"(?:relayboard/[a-z_]+\.py|tests/test_public\.py|README\.md|GLOSSARY\.md|pyproject\.toml)", path):
                raise ValueError(f"Unexpected fixture path: {path}")
            files[path] = archive.extractfile(member).read()
    return files

def frozen_input(path: str) -> bytes:
    payload = (ROOT / path).read_bytes()
    if hashlib.sha256(payload).hexdigest() != INPUT_SHA256[path]:
        raise ValueError(f"Frozen research input differs: {path}")
    return payload

def build(output: Path) -> None:
    fixture = load_fixture()
    packets = []
    for run, scenario, arm in ORDER:
        contents = dict(fixture)
        contents["TASK.md"] = strip_prompt(frozen_input(f"docs/benchmarks/candidates/{SPECS[scenario]}").decode()).encode()
        contents["tests/test_transfer_feature.py"] = frozen_input(
            f"{DESIGN}/public_tests/{scenario}-v0/test_public_feature.py")
        contents["RUN.md"] = (COMMON + ("\n\n" + G1 if arm == "G1" else "") + "\n").encode()
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w", compression=zipfile.ZIP_STORED) as archive:
            for name, data in sorted(contents.items()):
                archive.writestr(zipfile.ZipInfo(name), data)
        packets.append((run, scenario, arm, payload.getvalue()))
    output.mkdir(parents=True, exist_ok=False)
    (output / "contestants").mkdir()
    (output / "coordinator").mkdir()
    records = []
    for run, scenario, arm, payload in packets:
        (output / "contestants" / f"{run}.zip").write_bytes(payload)
        records.append({"run": run, "scenario": scenario, "arm": arm,
                        "sha256": hashlib.sha256(payload).hexdigest()})
    manifest = {"status": "prepared_not_run", "source_commit": BASE, "research_source_commit": SOURCE_RESEARCH, "runs": records}
    (output / "coordinator" / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New output directory outside contestant workspaces")
    build(parser.parse_args().output)
