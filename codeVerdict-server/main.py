from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import subprocess, sys, tempfile, os



app = FastAPI(title="CodeJudge")


# temporary storage, replaced by a database on Day 3
problems = [
    {"id": 1, "title": "Sum of Two Numbers",
     "description": "Read two integers and print their sum.",
     "tests": [{"input": "2 3", "output": "5"}, {"input": "10 20", "output": "30"}]},
    {"id": 2, "title": "Reverse a String",
     "description": "Read a string and print it reversed.",
     "tests": [{"input": "hello", "output": "olleh"}]},
]


class Submission(BaseModel):
    problem_id: int
    code: str


@app.get("/problems")
def list_problems():
    return [{"id": p["id"], "title": p["title"]} for p in problems]


@app.get("/problems/{problem_id}")
def get_problem(problem_id: int):
    for p in problems:
        if p["id"] == problem_id:
            return p
    raise HTTPException(status_code=404, detail="Problem not found")


@app.post("/submissions", status_code=201)
def submit(sub: Submission):
    problem = next((p for p in problems if p["id"] == sub.problem_id), None)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    verdict = judge(sub.code, problem["tests"])
    return {"problem_id": sub.problem_id, "verdict": verdict}


def run_code(code: str, test_input: str, timeout: int = 2):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(code)
        path = f.name
    try:
        result = subprocess.run(
            [sys.executable, path],
            input=test_input,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if result.returncode != 0:
            return "Runtime Error", result.stderr
        return "OK", result.stdout.strip()
    except subprocess.TimeoutExpired:
        return "Time Limit Exceeded", ""
    finally:
        os.remove(path)


def judge(code: str, tests: list):
    for t in tests:
        status, output = run_code(code, t["input"])
        if status != "OK":
            return status
        if output != t["output"].strip():
            return "Wrong Answer"
    return "Accepted"