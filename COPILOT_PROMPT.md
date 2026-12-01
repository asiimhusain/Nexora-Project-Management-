# Taskflow Development Instructions

## Purpose and technology

Taskflow is a web-only project and task management application. Keep the existing stack: Python, FastAPI, Pydantic, SQLAlchemy, Alembic, PostgreSQL, JWT, Argon2, React, JavaScript, React Router, Axios, Docker Compose, and GitHub Actions. Do not introduce Django, Next.js, React Native, or an alternate database.

## Project structure

- `backend/app/api/routes/`: HTTP routes, status codes, and dependency wiring.
- `backend/app/services/`: application workflows and SQLAlchemy operations.
- `backend/app/schemas/`: Pydantic request/response validation.
- `backend/app/models/`: SQLAlchemy entities and relationships.
- `backend/app/core/`: configuration, security, and centralized PBAC.
- `backend/app/db/`: database base and session.
- `backend/migrations/`: versioned Alembic schema changes.
- `backend/tests/`: isolated API tests.
- `frontend/src/pages/`: routed screens; `components/`: reusable UI; `services/`: API modules; `context/`: auth state.

## Non-negotiable architecture rules

- Keep authorization decisions in `backend/app/core/authorization.py` through `authorize(user, action, resource, ...)`. Do not create role fields, roles, role checks, or scattered controller-level permission rules. Every new protected operation must add a policy there and call it from the route.
- Current policies: members view projects; owner updates/deletes projects and manages membership; project members create tasks; task creators or assignees update tasks; only the project owner may delete Todo tasks; only authorized task editors may complete tasks after required-field validation.
- Keep HTTP routes thin and delegate workflows to the existing service modules. Avoid needless repositories, extra abstraction layers, dependencies, and heavyweight packages.
- Use environment-backed settings. Never commit secrets, passwords, generated local databases, or `.env`.
- Add a new Alembic revision for schema changes. Keep database constraints and indexes represented in ORM metadata and migrations.

## Backend conventions

- Validate payloads with Pydantic and return meaningful HTTP errors; use 401 for unauthenticated, 403 for denied policies, 404 for absent resources, 409 for uniqueness conflicts, and 422 for invalid input.
- Use SQLAlchemy queries and database-side filters/pagination; do not load all tasks to filter in Python.
- Use Argon2 password hashing. Keep logout session revocation and JWT validation intact.
- Do not hide unexpected exceptions. Preserve the centralized error handler and useful server logging.

## Frontend conventions

- React components use function components and React Router. Place network calls in `frontend/src/services/`.
- All protected access is still enforced by FastAPI PBAC; client route guards are only a navigation convenience.
- Keep forms validated, show loading/empty/error/success states, and confirm destructive actions. Keep API data real—no mock-data substitutes.
- Avoid unnecessary rerenders, duplicate requests, polling, dependencies, and elaborate animation.
- Maintain responsive web layouts; do not create a native mobile application.

## Testing and documentation

- Add focused backend API tests for new behavior and every new policy. Use the existing isolated SQLite fixtures; retain PostgreSQL migrations as the production schema source.
- Run backend tests and the frontend production build after relevant changes. Validate Docker changes with Compose when available.
- Update README, architecture/system/database docs, the functional checklist, and execution instructions when behavior or setup changes. Documentation must not promise features absent from code.
- Prefer small, precise changes and explain any necessary architectural deviation.
