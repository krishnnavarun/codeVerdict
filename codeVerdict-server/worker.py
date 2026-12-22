from database import Base, engine, SessionLocal
from models import Problem, Submission
from judge import judge
from jobs import dequeue

import time
from redis.exceptions import RedisError

Base.metadata.create_all(bind=engine)


def process(submission_id: int) -> None:
    db = SessionLocal()
    try:
        sub = db.get(Submission, submission_id)
        if sub is None:
            return
        sub.verdict = "Running"
        db.commit()

        problem = db.get(Problem, sub.problem_id)
        try:
            verdict = judge(sub.code, problem.test_cases)
        except Exception as e:
            print("Judge error:", e)
            verdict = "System Error"

        sub.verdict = verdict
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    print("Worker started, waiting for jobs...")
    while True:
        try:
            sid = dequeue()
        except RedisError as e:
            print("Redis problem, retrying in 3s:", e)
            time.sleep(3)
            continue

        if sid is not None:
            print(f"Judging submission {sid}")
            start = time.perf_counter()
            process(sid)
            print(f"Finished submission {sid} in {time.perf_counter() - start:.1f}s")