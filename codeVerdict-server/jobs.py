import os

import redis
from dotenv import load_dotenv

load_dotenv()

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
QUEUE_NAME = "judge_queue"
BLOCK_SECONDS = 5

# the socket timeout must be LONGER than the blocking wait
r = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_timeout=BLOCK_SECONDS + 10,
    socket_connect_timeout=5,
)


def enqueue(submission_id: int) -> None:
    r.lpush(QUEUE_NAME, submission_id)


def dequeue():
    item = r.brpop(QUEUE_NAME, timeout=BLOCK_SECONDS)
    return int(item[1]) if item else None