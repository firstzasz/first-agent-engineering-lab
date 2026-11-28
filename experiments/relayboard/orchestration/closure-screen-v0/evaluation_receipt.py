"""Coordinator-only evidence binding for the synthetic closure rehearsal."""
import hashlib
import json
import re
import stat

from bridge import WRITE_FILES
from controller import blinded_questions, digest, unique
from review import SCENARIOS

HEX = re.compile(r"[0-9a-f]{64}")
SCHEMA = "first-closure-synthetic-evaluation-v1"


def file_hash(data):
    return hashlib.sha256(data).hexdigest()


def file_inventory(root):
    """Hash regular packet files; reject links and special entries."""
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Expected a real inventory directory")
    hashes = {}
    for entry in sorted(root.rglob("*")):
        mode = entry.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        if not stat.S_ISREG(mode) or entry.stat().st_nlink != 1:
            raise ValueError("Nonregular or linked packet entry")
        hashes[entry.relative_to(root).as_posix()] = file_hash(entry.read_bytes())
    return hashes


def replay_inventory(initial, seal, expected_tail):
    """Rebuild expected final file hashes from accepted write receipts."""
    blinded_questions(seal, "receipt-check")  # verify closed disposition and record chain
    data = json.loads(seal, object_pairs_hook=unique)
    if data["tail"] != expected_tail:
        raise ValueError("Wrong trusted transcript tail")
    final = dict(initial)
    approved = False
    for i, entry in enumerate(data["records"]):
        body = entry["payload"]
        if entry["role"] == "operator" and body.get("event") == "approve":
            approved = True
        if entry["role"] != "model" or body["request"].get("op") != "write":
            continue
        following = data["records"][i + 1]
        if following["role"] != "result":
            raise ValueError("Missing write result")
        response = following["payload"]
        if response.get("status") != "ok" or response.get("exit") != 0:
            continue
        request = body["request"]
        path = request["path"]
        if not approved or path not in final or not WRITE_FILES.fullmatch(path):
            raise ValueError("Successful write outside approved source")
        final[path] = file_hash(request["text"].encode("utf-8"))
    return final


def record(run, archive_sha, seal, trusted_tail, initial, candidate, eval_input, evaluator_sha, outcome):
    """Create a synthetic-only receipt; capture inputs from the trusted operator."""
    if run not in SCENARIOS or not all(isinstance(value, str) and HEX.fullmatch(value)
                                      for value in (archive_sha, evaluator_sha)):
        raise ValueError("Invalid run, archive, or evaluator hash")
    expected = replay_inventory(initial, seal, trusted_tail)
    if expected != candidate:
        raise ValueError("Candidate inventory does not match accepted writes")
    if candidate != eval_input:
        raise ValueError("Evaluator input is not the same candidate")
    scenario = SCENARIOS[run]
    oracle = outcome["oracle"]
    public, independent = outcome["public_exit"], outcome["evaluator_exit"]
    if (type(public) is not int or public not in (0, 1)
            or type(independent) is not int or independent not in (0, 1)
            or oracle["scenario"] != scenario + "-v0"
            or type(oracle["passed"]) is not bool or oracle["passed"] != (independent == 0)
            or not isinstance(oracle["failures"], list)
            or any(not isinstance(f, str) or not f for f in oracle["failures"])
            or bool(oracle["failures"]) == oracle["passed"]):
        raise ValueError("Malformed or inconsistent evaluator outcome")
    return {"schema": SCHEMA, "run": run, "scenario": scenario, "archive_sha256": archive_sha,
            "transcript_tail": trusted_tail, "initial_inventory_sha256": digest(initial),
            "candidate_inventory_sha256": digest(candidate), "evaluator_source_sha256": evaluator_sha,
            "public_exit": public, "evaluator_exit": independent, "failures": list(oracle["failures"])}
