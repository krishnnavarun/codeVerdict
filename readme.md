# CodeVerdict

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![JWT](https://img.shields.io/badge/Auth-JWT-000000?logo=jsonwebtokens&logoColor=white)

**CodeVerdict** is an online judge for Python code. Users register and log in, submit a solution to a programming problem, and the system executes it against hidden test cases and returns a verdict: `Accepted`, `Wrong Answer`, `Runtime Error` or `Time Limit Exceeded`. Every submission is stored per user, and a leaderboard ranks users by the number of problems they have solved.

The backend is built with **FastAPI** and **SQLAlchemy**, and exposes a REST API with automatic interactive documentation.

---

## Table of Contents

- [CodeVerdict](#codeverdict)
  - [Table of Contents](#table-of-contents)
  - [Features](#features)
  - [How It Works](#how-it-works)
  - [Project Structure](#project-structure)
  - [Tech Stack](#tech-stack)
  - [Getting Started](#getting-started)
    - [Prerequisites](#prerequisites)
    - [Installation](#installation)
    - [Configuration](#configuration)
    - [Run the server](#run-the-server)
  - [Authentication](#authentication)
  - [API Reference](#api-reference)
    - [`POST /auth/register`](#post-authregister)
    - [`POST /auth/login`](#post-authlogin)
    - [`GET /problems`](#get-problems)
    - [`GET /problems/{problem_id}`](#get-problemsproblem_id)
    - [`POST /submissions` (requires token)](#post-submissions-requires-token)
    - [`GET /submissions` (requires token)](#get-submissions-requires-token)
    - [`GET /leaderboard`](#get-leaderboard)
  - [Data Model](#data-model)
  - [Verdicts](#verdicts)
    - [Example submissions for problem 1](#example-submissions-for-problem-1)
  - [Design Decisions](#design-decisions)
  - [Limitations and Security](#limitations-and-security)
  - [Future Improvements](#future-improvements)

---

## Features

- User registration and login with JWT authentication
- Passwords stored as salted Argon2 hashes, never as plain text
- Browse programming problems and view full problem statements
- Submit Python code and receive an instant verdict
- Judge each submission against multiple test cases, so hardcoded answers fail
- Execution time limit, so infinite loops cannot hang the server
- Per-user submission history with verdict and timestamp, stored in a relational database
- Leaderboard ranking users by distinct problems solved, with a tie-breaker on who got there first
- Test cases are never exposed through the API
- Request validation with clear error responses (`401`, `404`, `409`, `422`)
- Auto-generated interactive API docs at `/docs`

## How It Works

```
Client ── POST /submissions + JWT ──▶ FastAPI
                                        │
                                        ▼
                    Verify the token and load the current user
                                        │
                                        ▼
                         Validate request (Pydantic)
                                        │
                                        ▼
              Load the problem and its test cases (SQLAlchemy)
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
         Save the submission (linked to the user) with its verdict
                                        │
                                        ▼
                         Return the verdict as JSON
```

Judging stops at the first failing test case. The temporary file is always deleted afterwards, even if execution fails.

## Project Structure

```
codeVerdict/
├── README.md
├── .gitignore
├── codeVerdict-server/        # FastAPI backend
│   ├── main.py                # API routes, judging logic, startup and seed data
│   ├── database.py            # engine, session factory, Base, get_db dependency
│   ├── models.py              # SQLAlchemy models (tables)
│   ├── security.py            # password hashing, JWT creation, current-user dependency
│   ├── requirements.txt
│   └── .env                   # SECRET_KEY (not committed)
└── codeVerdict-client/        # Web client (coming soon)
```

Imports flow in one direction: `database.py` → `models.py` → `security.py` → `main.py`. This avoids circular imports and keeps the database connection, the table definitions, the authentication logic and the API routes separate.

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python 3 |
| Web framework | FastAPI |
| Validation | Pydantic |
| Server | Uvicorn (ASGI) |
| Database | SQLite |
| ORM | SQLAlchemy 2.x |
| Authentication | JWT (PyJWT), Argon2 password hashing (pwdlib) |
| Code execution | `subprocess` with timeout |

## Getting Started

### Prerequisites

- Python 3.10 or higher
- Git

### Installation

```bash
git clone <your-repo-url>
cd codeVerdict/codeVerdict-server

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

### Configuration

Create a `.env` file in `codeVerdict-server/` with a secret key used to sign tokens:

```
SECRET_KEY=your_generated_secret
```

Generate a value with:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Never commit `.env`. It is listed in `.gitignore`.

### Run the server

```bash
uvicorn main:app --reload
```

On first start, the server creates the database file (`codeverdict.db`) and adds two sample problems. The API runs at `http://127.0.0.1:8000`. Open `http://127.0.0.1:8000/docs` for the interactive documentation.

## Authentication

1. Register with `POST /auth/register`.
2. Log in with `POST /auth/login` to receive an access token (valid for 60 minutes).
3. Send the token with protected requests: `Authorization: Bearer <token>`.

In the interactive docs, click **Authorize**, enter your username and password, and the token is attached to every request automatically.

`POST /submissions` and `GET /submissions` require a valid token. Problems and the leaderboard are public.

## API Reference

### `POST /auth/register`

Creates a user.

**Request body**
```json
{ "username": "varun", "password": "test1234" }
```

**Response `201`**
```json
{ "id": 1, "username": "varun" }
```

**Errors:** `409` if the username is already taken, `422` for an invalid body.

### `POST /auth/login`

Authenticates a user. Expects form data (`username` and `password`), following the OAuth2 password flow.

**Response `200`**
```json
{ "access_token": "<jwt>", "token_type": "bearer" }
```

**Errors:** `401` for an incorrect username or password.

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

Returns one problem with its description. Test cases are not included.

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

### `POST /submissions` (requires token)

Submits code for judging and stores the result under the current user.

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
  "submission_id": 1,
  "problem_id": 1,
  "verdict": "Accepted"
}
```

**Errors**

| Status | Reason |
|---|---|
| `401` | Missing, invalid or expired token |
| `404` | The problem does not exist |
| `422` | The request body is missing a field or has the wrong type |

### `GET /submissions` (requires token)

Returns the current user's submissions, newest first. Users cannot see each other's submissions.

**Response `200`**
```json
[
  {
    "id": 1,
    "problem_id": 1,
    "verdict": "Accepted",
    "created_at": "2026-12-14T14:28:41.788822"
  }
]
```

### `GET /leaderboard`

Returns the top 10 users ranked by the number of distinct problems solved. Only `Accepted` submissions count, and solving the same problem repeatedly does not raise a score. Ties are broken by who reached their score first.

**Response `200`**
```json
[
  { "rank": 1, "username": "varun", "solved": 2 },
  { "rank": 2, "username": "arun", "solved": 1 }
]
```

## Data Model

```
users               problems                problem_cases              submissions
─────────────       ─────────────           ─────────────────          ─────────────────
id (PK)    ◀─┐      id (PK)      ◀───┐      id (PK)                    id (PK)
username     │      title             ├───── problem_id (FK)            problem_id (FK) ──▶ problems.id
password_hash│      description       │     input                      user_id (FK) ─────▶ users.id
created_at   │                        │     expected_output            code
             └────────────────────────┴───────────────────────────     verdict
                                                                        created_at
```

One user has many submissions, and one problem has many test cases and many submissions (one-to-many relationships enforced with foreign keys). Usernames are unique. Deleting a problem also deletes its test cases.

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
- **Hashed passwords, signed tokens.** Passwords are stored as salted Argon2 hashes. Tokens are signed with a secret key, so a token edited by the client fails verification and is rejected with `401`.
- **Identity from the token, not the request.** The user id comes from the verified token, so a client cannot submit or read data on behalf of another user.
- **Leaderboard counts distinct problems.** Using `COUNT(DISTINCT problem_id)` on `Accepted` submissions means resubmitting a solved problem cannot inflate a score.
- **One database session per request.** A `get_db` dependency opens a session for each request and always closes it afterwards.
- **Separate API and database models.** The Pydantic request models are kept apart from the SQLAlchemy models, so the API contract and the table structure can change independently.

## Limitations and Security

Submitted code currently executes **directly on the host machine** with no isolation, so it can read files and use the network. This version is intended for local development with trusted code only and **must not be deployed publicly as it is**.

Other current limitations:
- Judging runs inside the request, so a slow submission occupies the request until it finishes.
- Problems are added through seed data in code, since there is no admin interface.
- There is no rate limiting on login or submissions.
- SQLite is used for development. The schema is created automatically and there are no migrations, so changing a model requires recreating the database file.

## Future Improvements

- Isolated execution inside Docker containers with CPU, memory and network limits
- Background judging with a Redis queue and worker processes
- Migration to MySQL, with Docker Compose for local setup
- Automated tests with pytest and a GitHub Actions CI pipeline
- Deployment on AWS EC2
- Web client (`codeVerdict-client`)