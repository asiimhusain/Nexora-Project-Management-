# System Design

## System overview and components

Taskflow comprises a React browser application, Nginx static host/reverse proxy, FastAPI API, application services, SQLAlchemy ORM, Alembic migrations, and PostgreSQL. JWT signing and Argon2 password hashing run in the backend. Docker Compose provides the local multi-container runtime.

## Request lifecycle

```mermaid
sequenceDiagram
    participant UI as React page/service
    participant NG as Nginx
    participant API as FastAPI route
    participant SVC as Application service
    participant DEP as Auth dependency
    participant PBAC as Central policy
    participant ORM as SQLAlchemy
    participant PG as PostgreSQL
    UI->>NG: HTTPS/HTTP JSON request
    NG->>API: Proxy /api request
    API->>DEP: Resolve bearer user
    DEP->>ORM: Validate JWT session
    ORM->>PG: Load token session and user
    API->>SVC: Call application operation
    SVC->>PBAC: authorize(user, action, resource)
    PBAC->>ORM: Evaluate membership/ownership/task facts
    SVC->>ORM: Execute validated operation
    ORM->>PG: Query or transaction
    API-->>UI: JSON body and HTTP status
```

## Authentication and session design

Passwords are hashed with Argon2. Login issues an HMAC-signed JWT with subject, token ID, issued-at, and expiry claims, and writes the token ID to `auth_sessions`. Protected requests validate the JWT and corresponding non-revoked database session. Logout sets `revoked_at`; replaying that JWT is rejected. Access tokens expire after a configurable number of minutes. The browser persists the bearer token in `localStorage` to survive reloads; this is a trade-off against HttpOnly-cookie complexity and requires XSS prevention. Refresh tokens are not implemented.

## PBAC design

Authorization is policy-based and centralized in `backend/app/core/authorization.py`. There are no role records or role attributes.

| Action | Policy |
| --- | --- |
| View project | User has a project-membership row. |
| Update/delete project | User is project owner. |
| Manage members | User is project owner. |
| Create task | User is a project member. |
| Update task | User is task creator or current assignee. |
| Delete task | User owns the project and task status is `Todo`. |
| Complete task | User is an allowed task editor; task has an assignee, title, and description. |
| View task | User is a member of its project. |

Project membership is a resource relationship, not an RBAC role. The API returns 401 for unauthenticated requests and 403 for denied policies.

## Project and task workflows

Project creation sets the requester as owner and automatically inserts project membership. Project listing filters to membership. Owners may update/archive/delete a project, add existing users by email, and remove non-owner members. Removing a member clears their assignments on project tasks.

Task creation is restricted to project members. Assignees must also be project members. Task updates require creator/assignee authorization. Task deletion requires both Todo status and project ownership. Status transition to Completed validates assignee and non-blank title/description. Search, status/priority filters, and pagination run as database queries. Dashboard counts and recent records are computed from the requester's project memberships.

## API design

Routes are grouped under `/api/auth`, `/api/projects`, `/api/tasks`, and `/api/dashboard`. Pydantic schemas validate input; FastAPI documents the interface at `/docs` and `/openapi.json`. Task list responses include `items`, `total`, `page`, `page_size`, and `pages`.

## Database communication and errors

SQLAlchemy sessions are request-scoped. Alembic migrations are the schema source of truth. Expected invalid, missing, conflict, authentication, and authorization conditions return 4xx responses. Unhandled server errors are logged and return a generic 500 response without leaking exception details.

## Scalability, performance, and security considerations

- Membership, owner, task project/status/priority, creator, assignee, and token expiry lookups have indexes.
- Search/filter/pagination/counts run in PostgreSQL; task result pages are capped at 100.
- Recent dashboard lists are capped at five records; no polling or background workers are used.
- Argon2, JWT expiry, a database-backed revocation check, project membership checks, input constraints, and no committed production secrets reduce common risks.
- A shared database, stateless API instances, and signed access tokens support horizontal API scaling; the server-side revocation table remains the authoritative token session store.
- Future improvements may add rate limiting, structured audit logs, stronger deployment-specific TLS/secret management, and larger-scale search indexes if the deployment requires them.
