# Employee Leave Management System (Flask REST API + Flask Client)

Two-application Flask full-stack system separating the REST API (`api_app`) and the browser-facing client portal (`client_app`).

## Architecture Overview

- **Backend API (`api_app` — `[http://127.0.0.1:5001](http://127.0.0.1:5001)`):** Exposes JSON REST endpoints for authentication, leave requests, and admin user creation using Flask, Flask-SQLAlchemy, PyJWT, Werkzeug password hashing, Flask-Caching, and structured JSON logging.
- **Client Portal (`client_app` — `[http://127.0.0.1:5000](http://127.0.0.1:5000)`):** Renders Jinja2 + Bootstrap + jQuery AJAX views, maintains user state and JWT tokens in a server-side Flask session (`HttpOnly`, `SameSite=Lax`), protects state-changing AJAX calls with CSRF tokens, and proxies requests to `api_app`.

## Prerequisites & Setup

1. Create and activate a virtual environment from the project root:
```bash
python3 -m venv .venv
source .venv/bin/activate
```
2. Install dependencies for both applications:
```bash
pip install -r api_app/requirements.txt -r client_app/requirements.txt
```

## Environment Variables

Configure secrets and runtime settings via environment variables (do not commit real secrets or `.env` files with credentials):

- `API_SECRET_KEY` — Flask secret key for `api_app` (defaults to a dev placeholder).
- `JWT_SECRET_KEY` — Secret key used to sign/verify JWT tokens (defaults to a dev placeholder).
- `JWT_EXPIRES_MINUTES` — Token lifetime in minutes (default: `60`).
- `API_DATABASE_URL` — SQLAlchemy DB URL (default: `sqlite:///.../api_app/leave_api.db`).
- `CACHE_TYPE` & `CACHE_TTL_SECONDS` — Flask-Caching backend and TTL in seconds (defaults: `SimpleCache`, `60`).
- `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`, `SEED_ADMIN_NAME` — Initial admin account seeded when starting `api_app` against an empty database.
- `CLIENT_SECRET_KEY` — Flask session secret key for `client_app`.
- `API_BASE_URL` — Base URL of `api_app` (default: `[http://127.0.0.1:5001](http://127.0.0.1:5001)`).
- `LOG_DIR` / `API_LOG_DIR` / `CLIENT_LOG_DIR` & `LOG_LEVEL` — Log output directory and level (default: `logs/`).

## Running the Applications

Run each application in its own terminal with `.venv` active:

```bash
# Terminal 1: REST API on port 5001 (creates DB & seeds initial Admin if absent)
cd api_app && python run.py
```

```bash
# Terminal 2: Client Portal on port 5000
cd client_app && python run.py
```

## Key API Endpoints

- `POST /api/auth/login` — Authenticate email/password and return JWT + safe user info.
- `GET /api/auth/me` — Return current authenticated user (`Bearer` token required).
- `GET /api/users` & `POST /api/users` — List or create users (`Admin` only).
- `GET /api/leaves` — List leave requests (all for `Admin`, own requests for `Employee`).
- `POST /api/leaves` — Create a `Pending` leave request (`Employee`).
- `GET /api/leaves/<id>` — Fetch a leave request (`Admin` or record owner).
- `PUT` / `PATCH /api/leaves/<id>` — Update a `Pending` leave request (owner only).
- `DELETE /api/leaves/<id>` — Cancel/delete a `Pending` leave request (owner only).
- `PATCH /api/leaves/<id>/decision` — Approve or reject a `Pending` leave request (`Admin` only; locks decision once finalized).

## Caching & Structured Logging

- **Caching:** `list_leaves_for_user` caches scoped lists (`leaves:admin:all` and `leaves:employee:<id>`) using `SimpleCache` with configurable TTL and invalidates the affected cache keys immediately after create, update, cancel, or decision mutations. Authentication responses and tokens are never cached.
- **Logging:** Both apps emit structured JSON logs with rotating file handlers in `logs/api_app.log` and `logs/client_app.log` while excluding passwords, password hashes, tokens, and secrets.

## Running Tests

Tests run against isolated test configurations without needing live servers:

```bash
PYTHONPATH=api_app python -m pytest -v api_app/tests
PYTHONPATH=client_app python -m pytest -v client_app/tests
```
