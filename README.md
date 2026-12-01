# Taskflow

Taskflow is a lightweight project and task management web application inspired by Jira and Trello. It provides real PostgreSQL-backed project workspaces, task boards, JWT authentication, and centralized policy-based authorization (PBAC). The application is a web app; it does not use a mobile framework.

## Features

- Account registration, Argon2 password hashing, JWT access tokens, and database-backed session revocation on logout.
- Project CRUD, member invitations/removal, project visibility restricted to project members, and owner-only project administration.
- Task creation, details, editing, assignment, due dates, status and priority controls, text search, filters, and server-side pagination.
- Three-column Todo / In Progress / Completed board and project dashboard with live database statistics.
- One centralized PBAC module; no user roles are used.
- Alembic migrations, OpenAPI/Swagger, isolated SQLite API tests, Docker Compose, and GitHub Actions CI.

## Technology

- Backend: Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL, python-jose, pwdlib Argon2.
- Frontend: React 18, JavaScript, React Router, Axios, Vite, Nginx.
- Runtime: Docker, Docker Compose; GitHub Actions CI.

## Architecture

`frontend/` contains the browser application and static Nginx server. `/api` requests are proxied to FastAPI. `backend/app/api/routes/` handles HTTP and delegates application operations to `backend/app/services/`; policy decisions are centralized in `backend/app/core/authorization.py`. PostgreSQL stores users, projects, memberships, tasks, and revocable auth sessions. Alembic creates and updates the schema.

See [ARCHITECTURE.md](./ARCHITECTURE.md), [SYSTEM_DESIGN.md](./SYSTEM_DESIGN.md), and [DATABASE_DESIGN.md](./DATABASE_DESIGN.md).

## Prerequisites

- Docker Engine with Docker Compose v2.
- For running outside Docker: Python 3.12+, Node.js 20.19+ (or 22.12+), and PostgreSQL 16+.

No local Python, Node.js, or PostgreSQL installation is needed for the containerized path.

## Run with Docker Compose

1. Copy the sample configuration and replace its development values, especially the JWT key:

   ```powershell
   Copy-Item .env.example .env
   $bytes = New-Object byte[] 48
   $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
   $rng.GetBytes($bytes)
   [Convert]::ToBase64String($bytes)
   $rng.Dispose()
   ```

   Put the generated value into `JWT_SECRET_KEY` in `.env`. Use a unique URL-safe database password (letters/numbers) because Compose places it in the SQLAlchemy URL.
2. Start the application:

   ```powershell
   docker compose up --build
   ```

   Compose waits for PostgreSQL health, runs `alembic upgrade head` before starting FastAPI, then starts the frontend.
3. Open `http://localhost:8080`. Swagger UI is at `http://localhost:8080/docs`; the backend is also exposed at `http://localhost:8000/docs`.

The database persists in the `postgres_data` named volume. Stop containers with `docker compose down`. To intentionally remove development data as well, use `docker compose down -v`.

## Environment variables

Copy `.env.example` to `.env`; never commit `.env`.

| Variable | Purpose |
| --- | --- |
| `APP_ENV` | Environment label. |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | PostgreSQL container database and account. |
| `DATABASE_URL` | SQLAlchemy URL; Compose sets its internal service URL for the backend. |
| `JWT_SECRET_KEY` | Required signing key, at least 32 characters; generate a random value. |
| `JWT_ALGORITHM` | JWT signing algorithm (`HS256` by default). |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token and session expiry duration. |
| `BACKEND_PORT`, `FRONTEND_PORT` | Host ports for FastAPI and the web app. |
| `CORS_ORIGINS` | Allowed browser origins for local or standalone development. |

## Database and migrations

`backend/migrations/versions/0001_initial_schema.py` is the initial migration. Compose runs migrations automatically on backend startup. To run one explicitly:

```powershell
docker compose run --rm backend alembic upgrade head
```

For local development, create a Python virtual environment, install `requirements.txt`, set `DATABASE_URL` and `JWT_SECRET_KEY`, then run `alembic upgrade head` from `backend/`.

## API

Swagger/OpenAPI: `/docs`; OpenAPI JSON: `/openapi.json`.

Routes include:

- `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`
- `GET|POST /api/projects`, `GET|PATCH|DELETE /api/projects/{id}`, project member endpoints under `/api/projects/{id}/members`
- `GET|POST /api/tasks`, `GET|PATCH|DELETE /api/tasks/{id}`; query filters: `project_id`, `search`, `status`, `priority`, `page`, `page_size`
- `GET /api/dashboard`

All application APIs except registration and login require a bearer access token. Logout revokes the token's server-side session. Swagger provides an interactive API reference; a separate Postman collection is not required.

## Tests and frontend build

Backend tests use an isolated in-memory SQLite database and cover auth, CRUD, search/filter/pagination, and mandatory PBAC policies:

```powershell
cd backend
python -m pip install -r requirements.txt
$env:JWT_SECRET_KEY = "local-test-signing-key-at-least-32-characters"
$env:DATABASE_URL = "sqlite://"
python -m pytest -q
```

Build the browser bundle:

```powershell
cd frontend
npm ci
npm run build
```

## Assumptions and trade-offs

- Project owners are automatically added as project members to preserve project visibility. Only owners can edit/delete projects or manage membership.
- Membership changes are owner-only. Removing a member clears that person's task assignments in the project so assignments always refer to active members.
- A task must have an assignee, non-empty title, and non-empty description to transition to Completed. Task title and description are required information; due dates remain optional and are stored as date-only values.
- Task deletion is deliberately restricted to the project owner and Todo status. Task updates are allowed only to the creator or assignee, exactly as defined by the assignment.
- JWTs are short-lived access tokens with a database session row. This supports immediate logout revocation at the cost of one session lookup per authenticated request; no refresh-token system is included.
- The browser keeps the bearer token in `localStorage` for reload continuity. This avoids cookie/CSRF plumbing but makes prevention of cross-site scripting important; React renders user content as text, and production deployments should add a restrictive Content Security Policy.
- Search uses PostgreSQL `ILIKE` and pagination is database-side. SQLite test fixtures provide equivalent `ilike` behavior for tests.
- Email invitation uses an existing registered account; email delivery and invitation workflows are outside the mandatory scope.
- The frontend production build and SQLite-backed browser/API workflow were verified locally. Docker/PostgreSQL container startup was not run on this host because Docker is unavailable; the checked-in CI workflow builds both images in a Docker-enabled runner.

## Screenshots

Screenshots can be added here after the application is run in a browser.

## Additional guides

- [INSTRUCTIONS.md](./INSTRUCTIONS.md)
- [FUNCTIONAL_REQUIREMENTS.md](./FUNCTIONAL_REQUIREMENTS.md)
- [COPILOT_PROMPT.md](./COPILOT_PROMPT.md)
