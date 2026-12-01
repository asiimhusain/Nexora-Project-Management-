from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.models import Project, ProjectMember, Task, User


def visible_project_ids(user: User) -> Select[tuple[int]]:
    return select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)


def authorize(
    user: User,
    action: str,
    resource: Project | Task,
    db: Session,
    *,
    proposed: dict | None = None,
) -> None:
    """Apply the application's centralized, attribute-based authorization policies."""
    allowed = False

    if isinstance(resource, Project):
        is_member = db.scalar(
            visible_project_ids(user).where(ProjectMember.project_id == resource.id)
        ) is not None
        is_owner = resource.owner_id == user.id
        allowed = {
            "view_project": is_member,
            "update_project": is_owner,
            "delete_project": is_owner,
            "create_task": is_member,
            "manage_members": is_owner,
        }.get(action, False)

    elif isinstance(resource, Task):
        if action == "view_task":
            allowed = db.scalar(
                visible_project_ids(user).where(
                    ProjectMember.project_id == resource.project_id
                )
            ) is not None
        elif action == "update_task":
            allowed = resource.creator_id == user.id or resource.assignee_id == user.id
        elif action == "complete_task":
            changes = proposed or {}
            allowed = resource.creator_id == user.id or resource.assignee_id == user.id
            assignee_id = changes.get("assignee_id", resource.assignee_id)
            title = changes.get("title", resource.title)
            description = changes.get("description", resource.description)
            if allowed and (
                not assignee_id or not title or not title.strip() or not description or not description.strip()
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Completing a task requires an assignee, title, and description.",
                )
        elif action == "delete_task":
            project = db.get(Project, resource.project_id)
            allowed = (
                project is not None
                and project.owner_id == user.id
                and resource.status == "Todo"
            )

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to perform this action.",
        )


def authorize_task_update(user: User, task: Task, db: Session, changes: dict) -> None:
    authorize(user, "update_task", task, db)
    if changes.get("status", task.status) == "Completed" and any(
        field in changes for field in ("status", "title", "description", "assignee_id")
    ):
        authorize(user, "complete_task", task, db, proposed=changes)
