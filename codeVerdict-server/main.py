import subprocess, sys, tempfile, os

from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import Base, engine, SessionLocal, get_db
from models import Problem, ProblemCase, Submission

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
def submit(sub: SubmissionIn, db: Session = Depends(get_db)):
    problem = db.get(Problem, sub.problem_id)
    if problem is None:
        raise HTTPException(status_code=404, detail="Problem not found")

    verdict = judge(sub.code, problem.test_cases)

    record = Submission(problem_id=sub.problem_id, code=sub.code, verdict=verdict)
    db.add(record)
    db.commit()
    db.refresh(record)

    return {"submission_id": record.id, "problem_id": record.problem_id, "verdict": verdict}


@app.get("/submissions")
def list_submissions(db: Session = Depends(get_db)):
    rows = db.query(Submission).order_by(Submission.id.desc()).all()
    return [
        {"id": s.id, "problem_id": s.problem_id, "verdict": s.verdict, "created_at": s.created_at}
        for s in rows
    ]