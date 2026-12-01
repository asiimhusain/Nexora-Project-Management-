# Functional Requirements and Acceptance Checklist

Status meanings: **Implemented / API-tested** means exercised by the current automated tests; **Implemented / not runtime-verified** means the code/configuration exists but the required runtime was unavailable or not exercised; **Not implemented** is explicit and applies to optional bonus items only. These statuses describe current evidence, not an assumption of successful end-to-end Docker validation.

## Authentication

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| AUTH-01 | Register users | `backend/app/api/routes/auth.py`, `backend/app/schemas/schemas.py` | Valid account returns 201; duplicate email returns 409. | Implemented / API-tested |
| AUTH-02 | Hash passwords securely | `backend/app/core/security.py` | Argon2 hashes are stored; raw password is never persisted. | Implemented / API-tested |
| AUTH-03 | Authenticate users and issue JWT | `backend/app/api/routes/auth.py`, `backend/app/core/security.py` | Valid credentials return a signed expiring bearer token; invalid credentials return 401. | Implemented / API-tested |
| AUTH-04 | Protect API operations and validate tokens | `backend/app/api/dependencies.py` | Missing/invalid/expired/revoked tokens receive 401. | Implemented / API-tested |
| AUTH-05 | Logout invalidates the current session | `backend/app/api/routes/auth.py`, `backend/app/models/entities.py` | Logout revokes the token's database session; subsequent reuse receives 401. | Implemented / API-tested |
| AUTH-06 | Provide authenticated user details | `GET /api/auth/me` | Valid token returns the current user's public fields only. | Implemented / API-tested |

## Project Management

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| PROJ-01 | Create projects | `backend/app/api/routes/projects.py`, `frontend/src/pages/Projects.jsx` | Authenticated user creates an Active project and becomes owner/member. | Implemented / API-tested |
| PROJ-02 | List accessible projects and view details | Project routes, `frontend/src/pages/ProjectDetails.jsx` | Only member projects are listed or returned; non-member detail access is 403. | Implemented / API-tested |
| PROJ-03 | Update and delete project details | Project routes, project details page | Owner can update/delete; a non-owner cannot. Project delete cascades tasks/members. | Implemented / API-tested |
| PROJ-04 | Add and remove project members | Project routes, project details page | Owner can add an existing user by email and remove a non-owner; owner cannot be removed. | Implemented / API-tested |
| PROJ-05 | Track project attributes and timestamps | `backend/app/models/entities.py`, project schemas | Project has ID, name, description, owner, members, status, and timestamps. | Implemented / API-tested |

## Task Management

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| TASK-01 | Create, retrieve, update, and delete tasks | `backend/app/api/routes/tasks.py`, task/project detail pages | CRUD is database-backed and follows task policies. | Implemented / API-tested |
| TASK-02 | Store task attributes | Task model and schemas | Each task includes title, description, project, creator, optional assignee, status, priority, due date, and timestamps. | Implemented / API-tested |
| TASK-03 | Assign tasks to project members | Task route and project detail form | Non-member assignees are rejected; member assignees appear in task responses. | Implemented / API-tested |
| TASK-04 | Update status and due date | Task update route and task detail page | Valid status/date changes persist through the API. | Implemented / API-tested |
| TASK-05 | Search tasks | `GET /api/tasks?search=` | Title/description search is applied in the database. | Implemented / API-tested |
| TASK-06 | Filter by status and priority | `GET /api/tasks?status=&priority=` | Valid filters narrow database results; unsupported values return 422. | Implemented / API-tested |
| TASK-07 | Paginate listings | `GET /api/tasks?page=&page_size=` | Response includes items, total, page, page_size, pages; page size is capped at 100. | Implemented / API-tested |
| TASK-08 | Use Todo / In Progress / Completed and Low / Medium / High | Task model, Pydantic schemas, task board | Values are validated by schema and database checks. | Implemented / API-tested |
| TASK-09 | Require completion details | `backend/app/core/authorization.py` | Transition to Completed requires an assignee, non-empty title, and description. | Implemented / API-tested |

## PBAC

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| PBAC-01 | Centralized policy layer; no RBAC | `backend/app/core/authorization.py` | Authorization uses actor/action/resource facts; no role fields or role checks exist. | Implemented / API-tested |
| PBAC-02 | Project visibility | Authorization module, project routes | Only project members can view project details and tasks. | Implemented / API-tested |
| PBAC-03 | Project update/delete | Authorization module, project routes | Only owner may update or delete project details. | Implemented / API-tested |
| PBAC-04 | Task creation | Authorization module, task route | Only project members may create tasks. | Implemented / API-tested |
| PBAC-05 | Task update | Authorization module, task route | Creator or assignee may update; unrelated users receive 403. | Implemented / API-tested |
| PBAC-06 | Task deletion | Authorization module, task route | Deletion requires both owner status and Todo task status. | Implemented / API-tested |
| PBAC-07 | Task completion | Authorization module and task route | Completion requires an authorized editor and complete task fields. | Implemented / API-tested |
| PBAC-08 | Configurable policy file (bonus) | Not included | JSON/YAML rule configuration is optional and not implemented. | Not implemented (bonus) |

## Dashboard

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| DASH-01 | Show total and active projects | `/api/dashboard`, `frontend/src/pages/Dashboard.jsx` | Counts reflect projects accessible to the current user. | Implemented / API-tested through endpoints |
| DASH-02 | Show total, completed, and pending tasks | Dashboard route and page | Counts are calculated from PostgreSQL query results, not constants. | Implemented / API-tested through endpoints |
| DASH-03 | Show recent projects and tasks | Dashboard route and page | Recent lists are restricted to member projects and limited to five. | Implemented / API-tested through endpoints |

## Frontend

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| UI-01 | Login and registration | `frontend/src/pages/AuthPages.jsx` | Forms validate required fields and connect to auth APIs. | Implemented / Vite production build passed |
| UI-02 | Dashboard and project listing | Dashboard and Projects pages | Views display live backend project/task data and create projects. | Implemented / Vite production build passed |
| UI-03 | Project details and member management | ProjectDetails page | Board, member invite/removal, project edit/delete, and task creation use API. | Implemented / Vite production build passed |
| UI-04 | Task details and editing | TaskDetails page | Details, assignment, priority/status, due date, and authorized edits use API. | Implemented / Vite production build passed |
| UI-05 | Task board, search, filters, pagination | ProjectDetails page | Three status columns; search is debounced, filters and page controls call API. | Implemented / Vite production build passed |
| UI-06 | Protected routes | Auth context and ProtectedRoute | Unauthenticated users are redirected; backend remains authoritative. | Implemented / Vite production build passed |
| UI-07 | Responsive web experience | `frontend/src/styles.css` | Layout adapts to narrow screens without a native mobile app. | Implemented / Vite production build passed |

## User Experience

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| UX-01 | Form validation | Pydantic schemas and frontend forms | Invalid/missing fields are rejected and errors are displayed. | Implemented / API-tested; build passed |
| UX-02 | Loading, empty, error, and success states | `frontend/src/components/Feedback.jsx` and pages | Pages show feedback instead of a blank view. | Implemented / build passed |
| UX-03 | Confirm destructive actions and provide clear feedback | Project/task pages | Confirm dialogs precede deletes/removal; API errors and success messages are surfaced. | Implemented / build passed |
| UX-04 | Avoid unnecessary polling and heavy dependencies | Frontend services/pages | No polling, drag-and-drop package, or UI framework is used. | Implemented / static review |

## REST APIs

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| API-01 | REST routers and HTTP statuses | `backend/app/api/routes/` | CRUD uses HTTP verbs and expected 200/201/204/4xx responses. | Implemented / API-tested |
| API-02 | Input validation and consistent errors | Pydantic schemas and `backend/app/main.py` | Invalid inputs return 422; expected auth, not-found, conflict, and policy errors are meaningful. | Implemented / API-tested |
| API-03 | Swagger/OpenAPI | FastAPI app and Nginx config | `/docs` and `/openapi.json` are enabled and proxied in Compose. | Implemented / runtime not verified |

## Database

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| DB-01 | PostgreSQL primary relational schema | SQLAlchemy models and Compose | Users, projects, members, tasks, and sessions use PostgreSQL in deployed Compose configuration. | Implemented / PostgreSQL runtime not verified |
| DB-02 | Relationships, constraints, indexes, timestamps, cascades | Models and migration | ORM and initial Alembic migration encode PK/FK/unique/check/index/cascade behavior. | Implemented / migration runtime not verified |
| DB-03 | Versioned schema migration | `backend/migrations/` | `alembic upgrade head` ran against SQLite; PostgreSQL SQL generation passed, live PostgreSQL was unavailable. | Implemented / PostgreSQL runtime not verified |
| DB-04 | Document schema and ERD | `DATABASE_DESIGN.md` | Tables, relations, indexes, and cascade behavior are documented. | Implemented / documentation present |

## Testing

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| TEST-01 | Isolated backend/API tests | `backend/tests/` | Tests use in-memory SQLite and currently pass: 8 tests. | Implemented / 8 passed |
| TEST-02 | Authentication and session tests | `backend/tests/test_auth.py` | Registration/hash, invalid credentials/protection, and logout revocation are checked. | Implemented / API-tested |
| TEST-03 | Every mandatory PBAC policy | `backend/tests/test_projects_tasks.py` | Visibility, owner rules, member creation, creator/assignee update, deletion conjunction, and completion fields are exercised. | Implemented / API-tested |
| TEST-04 | Search, filter, pagination | Task API test | Search, status/priority filters, and page-size behavior use actual API queries. | Implemented / API-tested |
| TEST-05 | Frontend production build | CI workflow | `npm ci` and `npm run build` were run locally successfully; CI repeats both. | Implemented / build passed |
| TEST-06 | PostgreSQL and full-container end-to-end test | Compose/CI | SQLite Alembic + browser/API workflow passed; Docker/PostgreSQL Compose runtime was unavailable locally. | Not runtime-verified |

## Docker and CI/CD

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| DEV-01 | Backend and frontend Dockerfiles | `backend/Dockerfile`, `frontend/Dockerfile` | Backend installs Python deps; frontend builds React then serves Nginx. | Implemented / image build not run |
| DEV-02 | PostgreSQL Compose service and health checks | `docker-compose.yml` | Database health gates API startup; API health gates frontend; volume persists DB. | Implemented / runtime not verified |
| DEV-03 | Single Compose startup after env setup | `docker-compose.yml`, `.env.example` | `docker compose up --build` starts the three services after `.env` configuration. | Implemented / runtime not verified |
| DEV-04 | GitHub Actions CI bonus | `.github/workflows/ci.yml` | Workflow installs/tests backend, builds frontend, and builds both images. | Configured / not run locally |

## Documentation and Submission

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| DOC-01 | README overview, stack, architecture, setup, environment, migrations, API, assumptions, trade-offs | `README.md` | Run/test instructions match checked-in services and routes. | Implemented / present |
| DOC-02 | Copilot development guide | `COPILOT_PROMPT.md` | Project architecture, conventions, PBAC, tests, and performance rules are stated. | Implemented / present |
| DOC-03 | Architecture and system design | `ARCHITECTURE.md`, `SYSTEM_DESIGN.md` | Components, flows, security, performance, and Mermaid diagrams are documented. | Implemented / present |
| DOC-04 | Database design | `DATABASE_DESIGN.md` | Table/column/constraints/relationships/ERD match models and migration. | Implemented / present |
| DOC-05 | Practical run guide | `INSTRUCTIONS.md` | Start/stop/log/migration/test/build/reset/troubleshooting commands are documented. | Implemented / present |
| DOC-06 | Sample environment configuration | `.env.example` | Required variables are shown without a committed production secret. | Implemented / present |
| DOC-07 | API or Postman documentation | FastAPI `/docs`, OpenAPI | Interactive Swagger is enabled and Compose proxies it. | Implemented / runtime not verified |
| DOC-08 | Git history | Workspace root | Repository contains separate backend, frontend, and deployment commits with co-author trailers. | Implemented / commit history created |

## Optional features

| ID | Requirement | Implementation location | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| BONUS-01 | Drag-and-drop board | Not included | Status dropdown is provided as the lighter assignment-approved alternative. | Not implemented (bonus alternative used) |
| BONUS-02 | Refresh tokens, email, activity, attachments, cache, jobs, WebSockets, audit log | Not included | These are optional and intentionally omitted to keep the project lightweight. | Not implemented (bonus) |
