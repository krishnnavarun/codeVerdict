# CodeVerdict

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)

**CodeVerdict** is an online judge for Python code. A user submits a solution to a programming problem, and the system executes it against hidden test cases and returns a verdict: `Accepted`, `Wrong Answer`, `Runtime Error` or `Time Limit Exceeded`.

The backend is built with **FastAPI** and exposes a clean REST API with automatic interactive documentation.

---

## Table of Contents

- [Features](#features)
- [How It Works](#how-it-works)
- [Project Structure](#project-structure)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [API Reference](#api-reference)
- [Verdicts](#verdicts)
- [Design Decisions](#design-decisions)
- [Limitations and Security](#limitations-and-security)
- [Future Improvements](#future-improvements)

---

## Features

- Browse programming problems and view full problem statements
- Submit Python code and receive an instant verdict
- Judge each submission against multiple test cases, so hardcoded answers fail
- Execution time limit, so infinite loops cannot hang the server
- Test cases are never exposed through the API
- Request validation with clear error responses (`404`, `422`)
- Auto-generated interactive API docs at `/docs`

## How It Works

```
Client ── POST /submissions ──▶ FastAPI
                                  │
                                  ▼
                       Validate request (Pydantic)
                                  │
                                  ▼
                  Write code to a temporary .py file
                                  │
                                  ▼
          For each test case:
            run the file as a separate process (subprocess)
            feed the test input via stdin, apply a 2s timeout
            capture stdout, stderr and the exit code
                                  │
                                  ▼
          Compare output with the expected answer
                                  │
                                  ▼
                       Return the verdict as JSON
```

Judging stops at the first failing test case. The temporary file is always deleted afterwards, even if execution fails.

## Project Structure

```
CodeVerdict/
├── README.md
├── .gitignore
├── codeVerdict-Server/        # FastAPI backend
│   ├── main.py                # routes, judging logic
│   └── requirements.txt
└── codeVerdictClient/         # Web client (coming soon)
```

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3 |
| Web framework | FastAPI |
| Validation | Pydantic |
| Server | Uvicorn (ASGI) |
| Code execution | `subprocess` with timeout |

## Getting Started

### Prerequisites

- Python 3.10 or higher
- Git

### Installation

```bash
git clone <your-repo-url>
cd CodeVerdict/codeVerdict-Server

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### Run the server

```bash
uvicorn main:app --reload
```

The API runs at `http://127.0.0.1:8000`. Open `http://127.0.0.1:8000/docs` for the interactive documentation, where every endpoint can be tested from the browser.

## API Reference

### `GET /problems`

Returns all problems with their id and title. Test cases are not included.

**Response `200`**
```json
[
  { "id": 1, "title": "Sum of Two Numbers" },
  { "id": 2, "title": "Reverse a String" }
]
```

### `GET /problems/{problem_id}`

Returns one problem with its description.

**Response `200`**
```json
{
  "id": 1,
  "title": "Sum of Two Numbers",
  "description": "Read two integers and print their sum."
}
```

**Response `404`**
```json
{ "detail": "Problem not found" }
```

### `POST /submissions`

Submits code for judging.

**Request body**
```json
{
  "problem_id": 1,
  "code": "a, b = map(int, input().split())\nprint(a + b)"
}
```

**Response `201`**
```json
{
  "problem_id": 1,
  "verdict": "Accepted"
}
```

**Errors**

| Status | Reason |
|---|---|
| `404` | The problem does not exist |
| `422` | The request body is missing a field or has the wrong type |

## Verdicts

| Verdict | Meaning |
|---|---|
| `Accepted` | The output matched on every test case |
| `Wrong Answer` | The program ran correctly but produced a different output on a test case |
| `Runtime Error` | The program crashed with a non-zero exit code (for example, an unhandled exception) |
| `Time Limit Exceeded` | The program ran longer than the 2 second limit |

### Example submissions for problem 1

| Code | Verdict |
|---|---|
| `a, b = map(int, input().split())` then `print(a+b)` | Accepted |
| `print(5)` | Wrong Answer (passes the first test, fails the second) |
| `while True: pass` | Time Limit Exceeded |
| `print(1/0)` | Runtime Error |

## Design Decisions

- **Separate process per run.** User code runs in its own process rather than inside the API process, so a crash in submitted code cannot crash the server.
- **Timeout on every run.** Without it, a single `while True` submission would block a request forever.
- **Multiple test cases per problem.** One test case cannot distinguish a correct algorithm from a hardcoded answer.
- **Hidden tests.** Problem endpoints return only the title and description, so test inputs and expected outputs cannot be read by users.
- **Cleanup in `finally`.** Temporary files are removed whether the run succeeds, fails or times out.

## Limitations and Security

Submitted code currently executes **directly on the host machine** with no isolation, so it can read files and use the network. This version is intended for local development with trusted code only and **must not be deployed publicly as it is**. Problems are also stored in memory and reset when the server restarts.

## Future Improvements

- Persistent storage for problems and submissions (SQL database with SQLAlchemy)
- User accounts with JWT authentication
- Isolated execution inside Docker containers with CPU, memory and network limits
- Submission history and a leaderboard
- Automated tests with pytest
- Web client (`codeVerdictClient`)
- Containerized deployment on AWS