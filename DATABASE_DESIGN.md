# Database Design

## Overview and normalization

PostgreSQL stores normalized user, project, project-membership, task, and authentication-session data. Many-to-many project membership is represented by a join table with a composite primary key. Tasks retain creator and optional assignee references to users. No role, activity, refresh-token, or invitation table is required by the implemented scope.

All timestamps are stored as timezone-aware SQLAlchemy `DateTime` fields; the application writes UTC values. Names, descriptions, statuses, and priorities are stored as bounded strings/text and checked by the API and database where appropriate.

## Tables

| Table | Columns and constraints |
| --- | --- |
| `users` | `id` integer PK; `name` varchar(100) NOT NULL; `email` varchar(255) NOT NULL unique/indexed; `password_hash` varchar(255) NOT NULL; `created_at`, `updated_at` timestamps NOT NULL. |
| `projects` | `id` integer PK; `name` varchar(120) NOT NULL; `description` text NOT NULL; `status` varchar(20) NOT NULL with check `Active` or `Archived`; `owner_id` FK to users NOT NULL; timestamps NOT NULL. |
| `project_members` | `project_id` FK and `user_id` FK composite PK; `added_at` timestamp NOT NULL. Unique pair prevents duplicate membership. |
| `tasks` | `id` integer PK; `title` varchar(200) NOT NULL; `description` text NOT NULL; `status` varchar(20) NOT NULL check (`Todo`, `In Progress`, `Completed`); `priority` varchar(10) NOT NULL check (`Low`, `Medium`, `High`); nullable `due_date` DATE; `project_id` FK, `creator_id` FK NOT NULL; nullable `assignee_id` FK; timestamps NOT NULL. |
| `auth_sessions` | `token_id` varchar(36) PK; `user_id` FK NOT NULL; `expires_at` timestamp NOT NULL; nullable `revoked_at`. |

## Relationships

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : owns
    USERS ||--o{ PROJECT_MEMBERS : joins
    PROJECTS ||--o{ PROJECT_MEMBERS : contains
    PROJECTS ||--o{ TASKS : contains
    USERS ||--o{ TASKS : creates
    USERS o|--o{ TASKS : assigned
    USERS ||--o{ AUTH_SESSIONS : authenticates

    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        datetime created_at
        datetime updated_at
    }
    PROJECTS {
        int id PK
        string name
        text description
        string status
        int owner_id FK
        datetime created_at
        datetime updated_at
    }
    PROJECT_MEMBERS {
        int project_id PK, FK
        int user_id PK, FK
        datetime added_at
    }
    TASKS {
        int id PK
        string title
        text description
        string status
        string priority
        date due_date
        int project_id FK
        int creator_id FK
        int assignee_id FK
        datetime created_at
        datetime updated_at
    }
    AUTH_SESSIONS {
        string token_id PK
        int user_id FK
        datetime expires_at
        datetime revoked_at
    }
```

## Indexes

- Unique index `ix_users_email` supports account lookup and email uniqueness.
- `ix_projects_owner_id` supports owner queries.
- Composite primary key on `(project_id, user_id)` supports membership checks; `ix_project_members_user_project` supports listing memberships by user.
- `ix_tasks_project_id`, `ix_tasks_creator_id`, and `ix_tasks_assignee_id` support task and authorization queries; `ix_tasks_project_status_priority` supports common filtered board views.
- `ix_auth_sessions_user_expires` supports session and expiry lookups.

## Referential and cascade behavior

- Deleting a user cascades owned projects, project memberships, created tasks, and auth sessions; tasks assigned to a deleted user have `assignee_id` set to NULL.
- Deleting a project cascades memberships and tasks.
- Removing a member through the application clears that member's project task assignments before deleting membership.
- Task assignment is optional. The API validates that an assignee is currently a member of the task's project.

## Migration source

The initial schema is defined in `backend/migrations/versions/0001_initial_schema.py`. ORM definitions are in `backend/app/models/entities.py`. Compose runs `alembic upgrade head` before backend startup.
