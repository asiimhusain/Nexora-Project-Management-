# Architecture

## Overview

Taskflow uses a small client/server architecture. The React single-page web client talks to FastAPI over JSON HTTP. In the Compose deployment, Nginx serves the built application and proxies `/api` and API documentation paths to FastAPI. FastAPI validates requests, applies centralized PBAC, and uses SQLAlchemy to read/write PostgreSQL. Alembic owns schema evolution.

```mermaid
flowchart LR
    Browser[Browser: React + React Router]
    Nginx[Nginx static host and reverse proxy]
    API[FastAPI routers]
    Auth[JWT and session dependency]
    PBAC[Central authorization policy]
    ORM[SQLAlchemy models and queries]
    DB[(PostgreSQL)]
    Migrations[Alembic migrations]

    Browser -->|HTML, CSS, JS| Nginx
    Browser -->|Bearer JSON /api| Nginx
    Nginx -->|static SPA| Browser
    Nginx --> API
    API --> Auth
    API --> PBAC
    API --> ORM
    Auth --> ORM
    PBAC --> ORM
    ORM --> DB
    Migrations --> DB
```

## Frontend

`frontend/src/App.jsx` defines public login/registration pages and protected application routes. `AuthContext` holds the active browser session. `Layout` provides navigation; dashboard, project, project-detail, and task-detail pages own their screen-specific state. Reusable feedback components cover loading, empty, and error states. The service modules in `src/services/` are the only layer that calls Axios. The task board obtains filtered, paginated tasks from the API and offers a status dropdown rather than a drag-and-drop dependency.

## Backend

- `app/main.py`: application creation, CORS, router registration, health and unhandled-error logging.
- `app/api/routes/`: REST request/response mapping and dependency wiring.
- `app/services/`: authentication, project, task, and dashboard workflows and SQLAlchemy queries.
- `app/api/dependencies.py`: bearer-token, JWT, database session, and server-session validation.
- `app/schemas/`: Pydantic request/response validation.
- `app/models/entities.py`: normalized SQLAlchemy tables and relationships.
- `app/core/security.py`: Argon2 hashing and signed JWT creation.
- `app/core/authorization.py`: centralized action/resource PBAC. It has no user-role concept.
- `app/db/session.py`: SQLAlchemy engine and request-scoped sessions.
- `migrations/`: versioned Alembic schema.

The HTTP route layer delegates to small service modules. SQLAlchemy query construction stays in those services rather than adding a second repository layer for this small application.

## Service and component relationships

The API router is responsible for input/output and HTTP statuses, the Pydantic schema layer handles validation and serialization, service modules coordinate use cases and persistence, and SQLAlchemy models define storage. Authorization is a separate policy service. Business validation that depends on submitted fields is validated in schemas or services before commit; authorization decisions still pass through PBAC. There is no separate repository abstraction because it would duplicate the small set of endpoint operations.

## Authentication flow

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as FastAPI Auth API
    participant H as Argon2
    participant D as PostgreSQL
    B->>A: POST /api/auth/login (email, password)
    A->>D: Find user
    A->>H: Verify password hash
    A->>D: Store token ID, user ID, expiry
    A-->>B: Signed short-lived JWT
    B->>A: Protected request with Bearer JWT
    A->>A: Verify signature, subject, expiry
    A->>D: Verify session exists and is not revoked
    A-->>B: Authorized request result
    B->>A: POST /api/auth/logout
    A->>D: Set revoked_at
```

Registration and login are public. Every other application endpoint uses `get_current_user`; logout validates the active session before revoking it. Frontend token storage is for browser-session continuity only; API authorization remains authoritative.

## Authorization flow

Routes first establish that the resource exists, then call `authorize(user, action, resource, db)`. Policy checks use resource attributes and project membership records. Task completion also validates proposed completion fields through the same module. An unauthenticated or expired/revoked session yields 401; a policy denial yields 403.

## Database interaction

Each request obtains a SQLAlchemy `Session` from `get_db`. Queries restrict project/task data to the authenticated user's membership. The dashboard calculates counts and recent data in PostgreSQL. `AuthSession` stores token IDs so logout revocation takes effect immediately.

## Docker architecture

Compose starts PostgreSQL with a health check and persistent named volume, FastAPI after PostgreSQL is healthy, and Nginx/React after FastAPI health. The backend container applies Alembic migrations before serving. Nginx serves SPA routes with a fallback to `index.html`, and proxies API, health, and Swagger requests.
