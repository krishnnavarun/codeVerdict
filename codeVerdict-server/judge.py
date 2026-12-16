import subprocess, sys, tempfile, os, uuid


SANDBOX_IMAGE = "python:3.12-slim"
TIME_LIMIT = 2          # seconds the program itself may run
MEMORY_LIMIT = "128m"
OUTER_TIMEOUT = 15      # safety net: container start + run


def run_code(code: str, test_input: str):
    name = f"cv-{uuid.uuid4().hex[:12]}"
    with tempfile.TemporaryDirectory() as tmp:
        os.chmod(tmp, 0o755)
        path = os.path.join(tmp, "main.py")
        with open(path, "w", encoding="utf-8") as f:
            f.write(code)
        os.chmod(path, 0o644)

        cmd = [
            "docker", "run", "--rm", "-i",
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
            "--mount", f"type=bind,source={tmp},target=/sandbox,readonly",
            SANDBOX_IMAGE,
            "timeout", str(TIME_LIMIT), "python", "/sandbox/main.py",
        ]
        try:
            result = subprocess.run(
                cmd,
                input=test_input,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=OUTER_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True)
            return "Time Limit Exceeded", ""

    rc = result.returncode
    if rc == 0:
        return "OK", result.stdout.strip()
    if rc == 124:
        return "Time Limit Exceeded", ""
    if rc == 137:
        return "Memory Limit Exceeded", ""
    if rc in (125, 126, 127):
        return "System Error", result.stderr
    return "Runtime Error", result.stderr


def judge(code: str, cases):
    for case in cases:
        status, output = run_code(code, case.input)
        if status != "OK":
            return status
        if output != case.expected_output.strip():
            return "Wrong Answer"
    return "Accepted"