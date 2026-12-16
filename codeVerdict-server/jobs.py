import os

import redis
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
QUEUE_NAME = "judge_queue"

r = redis.Redis.from_url(REDIS_URL, decode_responses=True)


def enqueue(submission_id: int) -> None:
    r.lpush(QUEUE_NAME, submission_id)


def dequeue(timeout: int = 5):
    item = r.brpop(QUEUE_NAME, timeout=timeout)
    return int(item[1]) if item else None