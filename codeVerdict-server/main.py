import subprocess, sys, tempfile, os, uuid

from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel

from sqlalchemy.orm import Session
from sqlalchemy import func, desc, asc

from database import Base, engine, SessionLocal, get_db
from models import Problem, ProblemCase, Submission

from fastapi.security import OAuth2PasswordRequestForm
from models import Problem, ProblemCase, Submission, User
from security import hash_password, verify_password, create_access_token, get_current_user

Base.metadata.create_all(bind=engine)

app = FastAPI(title="CodeVerdict")


def seed():
    db = SessionLocal()
    try:
        if db.query(Problem).count() == 0:
            db.add_all([
                Problem(
                    title="Sum of Two Numbers",
                    description="Read two integers and print their sum.",
                    test_cases=[
                        ProblemCase(input="2 3", expected_output="5"),
                        ProblemCase(input="10 20", expected_output="30"),
                    ],
                ),
                Problem(
                    title="Reverse a String",
                    description="Read a string and print it reversed.",
                    test_cases=[
                        ProblemCase(input="hello", expected_output="olleh"),
                        ProblemCase(input="abc", expected_output="cba"),
                    ],
                ),
            ])
            db.commit()
    finally:
        db.close()

seed()

class SubmissionIn(BaseModel):
    problem_id: int
    code: str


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


@app.get("/problems")
def list_problems(db: Session = Depends(get_db)):
    problems = db.query(Problem).all()
    return [{"id": p.id, "title": p.title} for p in problems]


@app.get("/problems/{problem_id}")
def get_problem(problem_id: int, db: Session = Depends(get_db)):
    problem = db.get(Problem, problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")
    return {"id": problem.id, "title": problem.title, "description": problem.description}


@app.post("/submissions", status_code=201)
def submit(
    sub: SubmissionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    problem = db.get(Problem, sub.problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    verdict = judge(sub.code, problem.test_cases)

    record = Submission(
        problem_id=sub.problem_id, user_id=user.id, code=sub.code, verdict=verdict
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return {"submission_id": record.id, "problem_id": record.problem_id, "verdict": verdict}


@app.get("/submissions")
def my_submissions(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = (
        db.query(Submission)
        .filter(Submission.user_id == user.id)
        .order_by(Submission.id.desc())
        .all()
    )
    return [
        {"id": s.id, "problem_id": s.problem_id, "verdict": s.verdict, "created_at": s.created_at}
        for s in rows
    ]

class UserCreate(BaseModel):
    username: str
    password: str


@app.post("/auth/register", status_code=201)
def register(data: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == data.username).first():
        raise HTTPException(status_code=409, detail="Username already taken")
    user = User(username=data.username, password_hash=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"id": user.id, "username": user.username}


@app.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == form.username).first()
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    return {"access_token": create_access_token(user.id), "token_type": "bearer"}


@app.get("/leaderboard")
def leaderboard(db: Session = Depends(get_db)):
    rows = (
        db.query(
            User.username,
            func.count(func.distinct(Submission.problem_id)).label("solved"),
            func.max(Submission.created_at).label("last_accepted"),
        )
        .join(Submission, Submission.user_id == User.id)
        .filter(Submission.verdict == "Accepted")
        .group_by(User.id, User.username)
        .order_by(desc("solved"), asc("last_accepted"))
        .limit(10)
        .all()
    )
    return [
        {"rank": i + 1, "username": r.username, "solved": r.solved}
        for i, r in enumerate(rows)
    ]