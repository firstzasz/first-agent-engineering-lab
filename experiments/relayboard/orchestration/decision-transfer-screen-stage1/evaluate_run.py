"""Capture a contestant patch and run the lab evaluator on a separate copy."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from prepare import DESIGN, ORDER, ROOT


def execute(args, cwd: Path, env: dict[str, str] | None = None):
    return subprocess.run(args, cwd=cwd, env=env, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          timeout=60)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", choices=[entry[0] for entry in ORDER])
    parser.add_argument("workspace", type=Path)
    parser.add_argument("output", type=Path, help="A new evidence directory")
    args = parser.parse_args()
    work, output = args.workspace.resolve(), args.output.resolve()
    if work == ROOT or work.is_relative_to(ROOT) or output.is_relative_to(work):
        parser.error("the contestant, evaluator and evidence locations must be separate")
    _, scenario, _ = next(entry for entry in ORDER if entry[0] == args.run)
    output.mkdir(parents=True, exist_ok=False)

    with tempfile.TemporaryDirectory() as directory:
        scratch = Path(directory)
        snapshot = scratch / "workspace"
        shutil.copytree(work, snapshot, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        add = execute(["git", "add", "-A"], snapshot)
        if add.returncode:
            raise SystemExit(add.stdout)
        for filename, git_args in {
            "candidate.patch": ["git", "diff", "--cached", "--binary", "--no-ext-diff", "--no-textconv"],
            "base.txt": ["git", "rev-parse", "HEAD"],
            "changed-paths.txt": ["git", "diff", "--cached", "--name-status"],
        }.items():
            proc = execute(git_args, snapshot)
            if proc.returncode:
                raise SystemExit(proc.stdout)
            (output / filename).write_text(proc.stdout, encoding="utf-8")

        environment = dict(os.environ, PYTHONPATH=str(snapshot))
        public = execute([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                         snapshot, environment)
        (output / "public-tests.log").write_text(public.stdout, encoding="utf-8")
        result = output / "transfer.json"
        evaluator = execute([sys.executable, str(ROOT / DESIGN / "harness/evaluate_transfer.py"),
                             "--scenario", f"{scenario}-v0", "--workspace", str(snapshot),
                             "--output", str(result)], ROOT)
        (output / "evaluator.log").write_text(evaluator.stdout, encoding="utf-8")
        summary = {"run": args.run, "scenario": scenario,
                   "public_exit": public.returncode, "evaluator_exit": evaluator.returncode,
                   "evaluator_result_created": result.is_file()}
        (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(summary))


if __name__ == "__main__":
    main()
