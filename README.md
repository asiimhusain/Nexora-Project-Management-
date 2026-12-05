# Nexora

Nexora is a responsive project workspace for planning, tracking, and coordinating team work. It combines familiar kanban and list workflows with PostgreSQL-backed projects, JWT authentication, and centralized policy-based access control (PBAC). It is a web app, not a native mobile application.

###https://nexora-project-management-94ep.onrender.com

## Features

- Registration, Argon2 password hashing, expiring JWT access tokens, and database-backed logout revocation.
- Project creation, editing, archival/deletion, and owner-managed membership.
- Project keys, Kanban/Scrum board mode, project components, and configurable issue-status transitions.
- Member-only project visibility; task assignment is limited to project members.
- Jira-inspired issue keys and types, summaries, descriptions, reporters, assignees, priorities, statuses, labels, components, story points, and due dates.
- Parent-linked sub-tasks with same-project validation and issue-search support.
- Three-column drag-and-drop Todo / In Progress / Completed board, task list, and personal "My work" view.
- Backlog planning, persisted sprint lifecycle, active-sprint board, incomplete-issue rollover, and burndown-style reports.
- Issue relationships (blocks, relates to, duplicates), advanced issue search, and personal saved filters.
- Task labels, threaded comments, actionable checklists, and protected file attachments.
- Project and task activity timelines, member notifications, and project completion tracking.
- Collapsible workspace navigation, global issue search, quick create, keyboard shortcuts (`C` and `/`), sortable/filterable views, and responsive dashboards.
- Centralized PBAC rules with no role-based authorization.
- Alembic migrations, OpenAPI/Swagger, isolated SQLite API tests, Docker Compose, and GitHub Actions CI.

## Technology

- Backend: Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL, PyJWT, pwdlib Argon2, python-multipart.
- Frontend: React 18, JavaScript, React Router, Axios, Vite, Nginx.
- Runtime and CI: Docker Compose and GitHub Actions.

## Architecture

```mermaid
flowchart LR
    Browser[React browser app] -->|HTTP and static assets| Nginx[Nginx]
    Nginx -->|/api and /docs| API[FastAPI routes]
    API --> Auth[JWT and session validation]
    API --> PBAC[Central authorization policy]
    API --> Services[Application services]
    Services --> ORM[SQLAlchemy]
    Auth --> ORM
    PBAC --> ORM
    ORM --> DB[(PostgreSQL)]
    Migrations[Alembic] --> DB
```

- `frontend/src/` contains the React application; Nginx serves the built app and proxies API/documentation requests.
- `backend/app/api/routes/` maps HTTP requests and delegates workflows to `backend/app/services/`.
- `backend/app/core/authorization.py` contains the centralized authorization rules.
- `backend/app/models/` defines SQLAlchemy entities; `backend/migrations/` is the versioned schema source.
- FastAPI validates requests with Pydantic. SQLAlchemy performs database-side access, filtering, and pagination.

### Authentication and authorization

Passwords are hashed with Argon2. Login creates a signed, expiring JWT and a corresponding `auth_sessions` row. Protected requests validate both the token and its active database session; logout revokes that session immediately. Registration and login are public; other application API operations require a bearer token.

| Action | Policy |
| --- | --- |
| View a project, its tasks, activity, comments, checklist, or attachments | User must be a project member. |
| Edit/delete a project or manage members | User must own the project. |
| Manage project components or workflow configuration | User must own the project. |
| Create/start/complete sprints | User must be a project member. |
| Create a task | User must be a project member. |
| Update issue fields or create/remove issue links | User must be a project member for links; issue edits require the creator or current assignee. |
| Delete a task | User must own the project and the task must be Todo. |
| Complete an issue | User must be an allowed issue editor, the workflow must permit the transition, and the issue must have an assignee, title, and description. |
| Add comments, checklist items, or attachments | User must be a project member. |
| Delete an attachment | User must have uploaded it or own the project. |
| Read/update a notification | User must own it and still belong to its project. |
| View/manage saved filters | Each filter is restricted to its creator. |

Project membership is a resource relationship, not a user role. Expected unauthenticated requests return 401; authorization denials return 403.

### Data model

| Table | Purpose and key constraints |
| --- | --- |
| `users` | Account name, unique email, password hash, and timestamps. |
| `projects` | Unique project key, board mode, configured workflow transitions, name, description, status, owner, and timestamps. |
| `project_members` | Project/user join table with a composite primary key and `added_at`. |
| `project_components` | Project-scoped issue components with unique names per project. |
| `sprints` | Project sprint lifecycle, planned dates, starting scope, and timestamps. |
| `tasks` | Unique project-keyed issue ID, issue type, summary, status, priority, estimates, optional due date, component/sprint, project, reporter/creator, and assignee. |
| `task_links` | Same-project issue relationships with supported link types and duplicate/self-link constraints. |
| `sprint_events` | Scope and completion adjustments used to calculate actual burndown values. |
| `saved_filters` | User-owned advanced-search query text and timestamps. |
| `task_comments` | Task discussion with author and creation timestamp. |
| `task_checklist_items` | Ordered, individually completable task checklist. |
| `task_attachments` | File metadata and content stored in the database; uploads are limited to 10 MB. |
| `project_activities` | Append-only project/task activity feed with actor and summary. |
| `notifications` | Per-member read state for project activity. |
| `auth_sessions` | JWT token ID, user, expiry, and optional revocation timestamp. |

Projects have many members, tasks, components, sprints, and activity entries. Tasks reference their project, creator/reporter, optional assignee, component and sprint, labels, comments, checklist items, attachments, and issue links. Deleting a project cascades to its tasks and memberships; removing a member through the application clears that member's task assignments. Attachments are returned as downloads only after project-membership authorization; uploaded names are sanitized and response content is marked `nosniff`. Sprint reports use persisted scope/completion events rather than placeholder chart data. The schema is defined in `backend/app/models/entities.py` and the Alembic revisions under `backend/migrations/versions/`.

## Requirements and scope

Implemented functionality includes authentication/session revocation, project and member management, issue CRUD and assignment, configurable JSON/YAML PBAC policies, Kanban and Scrum workflows, sprint planning/lifecycle/reporting, configurable status transitions, issue links, saved searches, collaboration, project activity and notifications, progress summaries, and responsive web pages. Not included are refresh tokens, email delivery, background jobs, WebSockets, and external integrations.

Important behavior and trade-offs:

- Project owners are automatically project members. Only owners can edit/delete projects or manage membership.
- Removing a member clears their task assignments so assignments remain limited to active project members.
- Task title and description are required; due dates are optional and stored as calendar dates to avoid timezone shifts.
- Boards and backlog planning support native browser drag-and-drop and keep status/sprint selectors for keyboard-accessible updates.
- Advanced search intentionally implements a documented JQL-inspired subset (`AND`, equality/inequality, `IN`, text matching, and `ORDER BY`); it does not claim full Jira JQL compatibility.
- Sprint estimates use story points when set and otherwise count each issue as one unit. Starting scope and subsequent active-sprint changes are persisted for the burndown report.
- `C` opens quick issue creation and `/` focuses global issue search when focus is outside a form control.
- JWTs are short-lived and checked against the database on each authenticated request. No refresh-token flow is included.
- The browser stores the bearer token in `localStorage` for reload continuity. This avoids cookie/CSRF plumbing but makes XSS prevention important; production deployments should use a restrictive Content Security Policy.
- Search uses PostgreSQL `ILIKE`; filtering, counts, and pagination run in the database. SQLite is used for isolated API tests.
- Invitations add an existing registered account; email delivery is outside the implemented scope.
- Labels are stored on each task. Attachments are stored in the relational database and capped at 10 MB per file.

## Prerequisites

- Containerized run: Docker Engine with Docker Compose v2.
- Local development: Python 3.12+, Node.js 20.19+ (or 22.12+), and PostgreSQL 16+.

No local Python, Node.js, or PostgreSQL installation is needed for the Docker path.

## Configuration

Copy `.env.example` to `.env` in the project root and replace its placeholder values. If a `.env` already exists, preserve its local values rather than overwriting it; never commit `.env`. These are the settings to provide:

```dotenv
APP_ENV=development
POSTGRES_DB=taskflow
POSTGRES_USER=taskflow
POSTGRES_PASSWORD=replace_with_url_safe_password
JWT_SECRET_KEY=replace_with_a_random_key_at_least_32_characters
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
BACKEND_PORT=8000
FRONTEND_PORT=8080
CORS_ORIGINS=http://localhost:8080,http://127.0.0.1:8080,http://localhost:5173
AUTHORIZATION_POLICY_FILE=app/core/policies/authorization.json
DATABASE_URL=postgresql+psycopg://taskflow:replace_with_url_safe_password@localhost:5432/taskflow
```

Generate a signing key in PowerShell, then put the output in `JWT_SECRET_KEY`:

```powershell
$bytes = New-Object byte[] 48
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$rng.GetBytes($bytes)
[Convert]::ToBase64String($bytes)
$rng.Dispose()
```

Use a URL-safe letters/numbers value for `POSTGRES_PASSWORD`, because Compose inserts it into the SQLAlchemy connection URL. Compose supplies the backend's internal `DATABASE_URL` automatically; the `localhost` value above is for running the backend directly on the host.

| Variable | Purpose |
| --- | --- |
| `APP_ENV` | Environment label. |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | PostgreSQL database and account used by Compose. |
| `DATABASE_URL` | SQLAlchemy connection string; overridden for the backend container by Compose. |
| `JWT_SECRET_KEY` | Required signing key of at least 32 characters. Use a unique random value. |
| `JWT_ALGORITHM` | JWT signing algorithm; defaults to `HS256`. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Access-token and server-session lifetime. |
| `BACKEND_PORT`, `FRONTEND_PORT` | Host ports; defaults are 8000 and 8080. |
| `CORS_ORIGINS` | Allowed browser origins for local/standalone development. |
| `AUTHORIZATION_POLICY_FILE` | Optional path to a JSON (`.json`) or YAML (`.yaml`/`.yml`) centralized PBAC policy file. Defaults to `backend/app/core/policies/authorization.json`; invalid files prevent the backend from starting. |
| `VITE_API_URL` | Optional frontend API base URL, injected at image build time. Leave blank for the same-origin `/api` route proxied by Nginx (recommended for Compose). |

The policy format is versioned, defaults to deny, and supports `all`, `any`, `not`, `eq`, `ne`, `in`, `contains`, and `truthy` conditions over a fixed set of subject/resource/proposed attributes. Matching deny rules override allows. The built-in policy file preserves the owner, project-member, task creator/assignee, attachment uploader, notification recipient, and saved-filter ownership rules. Conditions are interpreted by the policy evaluator; policy files are never executed as code. JSON is the default format; PyYAML is used only when configuring a YAML file.

## Run with Docker Compose

```powershell
docker compose up --build
```

Compose waits for PostgreSQL health, applies Alembic migrations before starting FastAPI, then starts the frontend. Open:

- App: `http://localhost:8080`
- Swagger UI: `http://localhost:8080/docs` (also `http://localhost:8000/docs`)
- Health check: `http://localhost:8080/health`

The database persists in the `postgres_data` volume. Stop services with `docker compose down`. To intentionally delete the development database as well, use `docker compose down -v` (destructive).

### Public-domain deployment

Terminate HTTPS at a trusted reverse proxy or hosting load balancer and serve the frontend and API on the same public origin where possible. Set `APP_ENV=production`, replace `JWT_SECRET_KEY` with a unique random value of at least 32 characters, use a unique URL-safe PostgreSQL password, set `CORS_ORIGINS` to the exact HTTPS frontend origins that need browser access, and keep the database port private. Keep `VITE_API_URL` empty for the same-origin `/api` proxy; if the API is hosted on a different origin, set it to the public API base (for example `https://api.example.com/api`) before building and include the exact frontend origin in `CORS_ORIGINS`. Rebuild the frontend after changing this build-time setting. Configure DNS, TLS renewal, inbound firewall rules, backups, and monitoring in the hosting platform; do not expose `.env` or database dumps publicly.

## Local development

### Backend

From the repository root:

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:DATABASE_URL = "postgresql+psycopg://taskflow:your_password@localhost:5432/taskflow"
$env:JWT_SECRET_KEY = "replace-with-a-random-key-at-least-32-characters"
python -m alembic upgrade head
uvicorn app.main:app --reload
```

Ensure PostgreSQL is running and that the connection details match. The application requires `DATABASE_URL` and `JWT_SECRET_KEY`.

### Frontend

```powershell
Set-Location frontend
npm ci
npm run dev
```

## Database migrations

Alembic revisions under `backend/migrations/versions/` are the schema source of truth. Revision `0003_jira_agile` adds project keys, issue metadata, components, sprints, issue links, and saved filters with backfills for existing records. Compose applies migrations on startup. To run the current migration manually:

```powershell
docker compose run --rm backend alembic upgrade head
```

For local development, run `python -m alembic upgrade head` from `backend/` after setting `DATABASE_URL` and `JWT_SECRET_KEY`.

## API reference

FastAPI exposes Swagger at `/docs` and OpenAPI JSON at `/openapi.json`. Main route groups:

- Authentication: `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me`.
- Projects: `GET|POST /api/projects`, `GET|PATCH|DELETE /api/projects/{id}`, member operations under `/api/projects/{id}/members`, metrics at `/metrics`, and activity at `/activity`.
- Tasks: `GET|POST /api/tasks`, `GET|PATCH|DELETE /api/tasks/{id}`, plus comments, checklist, and protected attachment upload/download endpoints under `/api/tasks/{id}`.
- Agile workspace: project components and sprints under `/api/projects/{id}`, backlog at `/api/projects/{id}/backlog`, active-sprint issues and burndown under `/api/sprints/{id}`, and issue links under `/api/tasks/{id}/links`.
- Advanced search: `GET /api/issues/search?jql=...`; saved personal filters: `GET|POST /api/filters` and `DELETE /api/filters/{id}`.
- My work: `GET /api/tasks/mine`; notifications: `GET /api/notifications`, `PATCH /api/notifications/{id}/read`, and `PATCH /api/notifications/read-all`.
- Dashboard: `GET /api/dashboard`.

Task-list responses include `items`, `total`, `page`, `page_size`, `pages`, and counts by status. Search, filters, sorting, and pagination run in the database; page size is capped at 100.

## Tests and production build

Backend tests use an isolated in-memory SQLite database and cover authentication and session revocation, project/task CRUD, centralized PBAC, sprint planning and rollover, burndown, issue metadata and links, saved-search query validation, search/filter/sort/pagination, collaboration workflows (comments, checklists, attachments, activity, and notifications), My Work, and project/dashboard metrics:

```powershell
Set-Location backend
python -m pip install -r requirements.txt
$env:JWT_SECRET_KEY = "local-test-signing-key-at-least-32-characters"
$env:DATABASE_URL = "sqlite://"
python -m pytest -q
```

Build the frontend:

```powershell
Set-Location frontend
npm ci
npm run build
```

The backend tests use isolated SQLite fixtures. A separate local audit exercised the API against PostgreSQL and verified Alembic reports no schema drift. Docker Compose was also built and started locally; all service health checks passed, the database reached the latest migration, and API data survived a Compose restart.

## Operations and troubleshooting

```powershell
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f db
```

- Missing environment values: check the root `.env`; ensure PostgreSQL variables and a 32+ character `JWT_SECRET_KEY` are set.
- Database not ready: inspect `docker compose logs db`; backend startup is gated on the database health check.
- Migration error: inspect backend logs, then run `docker compose run --rm backend alembic upgrade head`.
- Port conflict: change `BACKEND_PORT` or `FRONTEND_PORT` in `.env` and restart Compose.
- Login returns 401: verify the account credentials; register again if the database volume was reset.
- Browser API errors: confirm the frontend/backend services are healthy and open the Compose frontend URL.

## Development guidelines

- Keep the existing Python/FastAPI/PostgreSQL and React/JavaScript stack; do not introduce a second framework or database without a concrete requirement.
- Keep HTTP routes thin and delegate workflows to `backend/app/services/`.
- Keep authorization centralized in `backend/app/core/authorization.py`; do not add roles or scatter policy checks.
- Add an Alembic revision for schema changes and keep ORM metadata/migrations consistent.
- Validate API inputs with Pydantic, return meaningful HTTP errors, and do not silently hide unexpected exceptions.
- Use database-side filtering/pagination, focused tests for new behavior, and avoid unnecessary dependencies or abstractions.
- Keep secrets, local databases, and `.env` out of version control.
