"""Run one local command with an explicit filesystem, PID and network boundary.

This is a command-worker primitive, NOT an LLM client or a general hardened
sandbox. The controller stays outside and must never offer arbitrary host
tools, credentials, inherited channels or an unconfined fallback.
"""
import argparse
import json
import os
import selectors
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

def run(work: Path, command: list[str], *, writable: bool = False,
        timeout: int = 60, max_capture: int | None = None) -> subprocess.CompletedProcess:
    if not work.is_absolute() or not work.is_dir() or work.is_symlink():
        raise ValueError("Expected an absolute real packet directory")
    if not command:
        raise ValueError("Expected a command")
    argv = ["unshare", "-Urn", "--", "bwrap", "--unshare-user", "--unshare-pid",
            "--unshare-ipc", "--unshare-uts", "--die-with-parent", "--new-session",
            "--clearenv", "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp",
            "--dir", "/home", "--setenv", "HOME", "/home",
            "--setenv", "PATH", "/usr/bin", "--setenv", "PYTHONDONTWRITEBYTECODE", "1"]
    for path in ("/usr", "/lib", "/lib64"):
        if Path(path).exists():
            argv.extend(["--ro-bind", path, path])
    argv.extend(["--bind" if writable else "--ro-bind", str(work), "/packet",
                 "--chdir", "/packet", "--", *command])
    if max_capture is not None:
        return bounded_process(argv, timeout, max_capture)
    return subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=timeout, check=False)


class CaptureLimit(RuntimeError):
    """The worker exceeded the maximum combined bytes from stdout and stderr."""


def bounded_process(argv: list[str], timeout: int, max_capture: int) -> subprocess.CompletedProcess:
    if type(max_capture) is not int or max_capture <= 0:
        raise ValueError("Expected a positive capture limit")
    stop_at = time.monotonic() + timeout
    with subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, start_new_session=True) as proc:
        buffers = {proc.stdout: bytearray(), proc.stderr: bytearray()}
        captured = 0
        try:
            with selectors.DefaultSelector() as sel:
                for stream in buffers:
                    sel.register(stream, selectors.EVENT_READ)
                while sel.get_map():
                    remaining = stop_at - time.monotonic()
                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(argv, timeout)
                    for key, _ in sel.select(remaining):
                        chunk = os.read(key.fd, min(8192, max_capture - captured + 1))
                        if not chunk:
                            sel.unregister(key.fileobj)
                            continue
                        captured += len(chunk)
                        if captured > max_capture:
                            raise CaptureLimit("Worker output exceeded capture limit")
                        buffers[key.fileobj].extend(chunk)
            code = proc.wait(timeout=max(0, stop_at - time.monotonic()))
        except BaseException:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise
        return subprocess.CompletedProcess(
            argv, code, buffers[proc.stdout].decode("utf-8", "replace"),
            buffers[proc.stderr].decode("utf-8", "replace"))

PROBE = """
import json, os, pathlib, sys
probe = dict(packet=pathlib.Path('/packet/visible.txt').read_text() == 'packet-only',
             host_path_absent=not pathlib.Path(sys.argv[1]).exists(),
             clean_environment='FIRST_CLOSURE_HOST_SENTINEL' not in os.environ,
             net_namespace=os.readlink('/proc/self/ns/net'),
             pid_namespace=os.readlink('/proc/self/ns/pid'))
try:
    pathlib.Path('/packet/probe-write.txt').write_text('written')
except OSError:
    probe['packet_writable'] = False
else:
    probe['packet_writable'] = True
print(json.dumps(probe))
"""

def self_check() -> dict:
    with tempfile.TemporaryDirectory(prefix="closure-isolation-") as temp:
        root = Path(temp)
        work = root / "packet"
        work.mkdir()
        (work / "visible.txt").write_text("packet-only")
        sentinel = root / "outside.txt"
        sentinel.write_text("synthetic coordinator marker")
        host_env = "FIRST_CLOSURE_HOST_SENTINEL"
        old = os.environ.get(host_env)
        os.environ[host_env] = "synthetic"
        try:
            for writable in (False, True):
                result = run(work, ["/usr/bin/python3", "-c", PROBE, str(sentinel)],
                             writable=writable)
                if result.returncode:
                    return {"passed": False, "error": result.stderr.strip()}
                observed = json.loads(result.stdout)
                observed["network_namespace_separated"] = (
                    observed.pop("net_namespace") != os.readlink("/proc/self/ns/net"))
                observed["pid_namespace_separated"] = (
                    observed.pop("pid_namespace") != os.readlink("/proc/self/ns/pid"))
                observed["write_policy_enforced"] = (observed.pop("packet_writable") == writable
                    and (work / "probe-write.txt").exists() == writable)
                if not all(observed.values()):
                    return {"passed": False, "observed": observed}
                if not writable:
                    ro = observed
                else:
                    rw = observed
        finally:
            if old is None:
                os.environ.pop(host_env, None)
            else:
                os.environ[host_env] = old
        return {"passed": True, "question_phase": ro, "implementation_phase": rw}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--self-check", action="store_true", required=True)
    p.parse_args()
    report = self_check()
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["passed"] else 1)
