import os
import subprocess
import tempfile
import threading
import uuid

SANDBOX_IMAGE = "python:3.12-slim"
TIME_LIMIT = 2              # seconds one test case may run
MEMORY_LIMIT = "128m"
CONTAINER_LIFETIME = 120    # the container removes itself after this, even if the worker dies
OUTPUT_LIMIT = 64 * 1024    # bytes of output we keep per test case
EXEC_TIMEOUT = 15           # safety net for one test case


def start_container(code_dir: str, name: str) -> bool:
    cmd = [
        "docker", "run", "-d", "--rm",
        "--name", name,
        "--network", "none",
        "--memory", MEMORY_LIMIT, "--memory-swap", MEMORY_LIMIT,
        "--cpus", "0.5",
        "--pids-limit", "64",
        "--read-only",
        "--tmpfs", "/tmp:rw,noexec,size=16m",
        "--cap-drop", "ALL",
        "--security-opt", "no-new-privileges",
        "--user", "65534:65534",
        "-e", "PYTHONDONTWRITEBYTECODE=1",
        "--mount", f"type=bind,source={code_dir},target=/sandbox,readonly",
        SANDBOX_IMAGE,
        "sleep", str(CONTAINER_LIFETIME),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired:
        return False
    return result.returncode == 0


def run_case(name: str, test_input: str):
    cmd = ["docker", "exec", "-i", name,
           "timeout", str(TIME_LIMIT), "python", "/sandbox/main.py"]
    proc = subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )

    timed_out = threading.Event()

    def on_timeout():
        timed_out.set()
        proc.kill()

    killer = threading.Timer(EXEC_TIMEOUT, on_timeout)
    killer.start()
    try:
        try:
            proc.stdin.write(test_input.encode("utf-8"))
            proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass

        kept = bytearray()
        total = 0
        while True:
            chunk = proc.stdout.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if len(kept) < OUTPUT_LIMIT:
                kept += chunk[: OUTPUT_LIMIT - len(kept)]
        proc.wait()
    finally:
        killer.cancel()

    rc = proc.returncode
    if timed_out.is_set():
        return "Time Limit Exceeded", ""
    if total > OUTPUT_LIMIT:
        return "Output Limit Exceeded", ""
    if rc == 0:
        return "OK", kept.decode("utf-8", errors="replace").strip()
    if rc == 124:
        return "Time Limit Exceeded", ""
    if rc == 137:
        return "Memory Limit Exceeded", ""
    if rc in (125, 126, 127):
        return "System Error", ""
    return "Runtime Error", ""


def judge(code: str, cases):
    name = f"cv-{uuid.uuid4().hex[:12]}"
    with tempfile.TemporaryDirectory() as tmp:
        os.chmod(tmp, 0o755)
        path = os.path.join(tmp, "main.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(code)
        os.chmod(path, 0o644)

        if not start_container(tmp, name):
            return "System Error"
        try:
            for case in cases:
                status, output = run_case(name, case.input)
                if status != "OK":
                    return status
                if output != case.expected_output.strip():
                    return "Wrong Answer"
            return "Accepted"
        finally:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True)