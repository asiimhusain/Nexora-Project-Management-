from fastapi import HTTPException, status
from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.policy import evaluate_policy, load_policy
from app.models import Notification, Project, ProjectMember, SavedFilter, Task, User


def visible_project_ids(user: User) -> Select[tuple[int]]:
    return select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)


def authorize(
    user: User,
    action: str,
    resource: Project | Task | Notification | SavedFilter,
    db: Session,
    *,
    proposed: dict | None = None,
) -> None:
    """Apply the configured, centralized attribute-based authorization policy."""
    project_owner_id: int | None = None
    member_project_id: int | None = None
    if isinstance(resource, Project):
        resource_type = "Project"
        member_project_id = resource.id
        project_owner_id = resource.owner_id
        resource_values = {"id": resource.id, "owner_id": resource.owner_id}
    elif isinstance(resource, SavedFilter):
        resource_type = "SavedFilter"
        resource_values = {"id": resource.id, "user_id": resource.user_id}
    elif isinstance(resource, Task):
        resource_type = "Task"
        member_project_id = resource.project_id
        project = (
            db.get(Project, resource.project_id)
            if action in {"delete_task", "delete_attachment"}
            else None
        )
        project_owner_id = project.owner_id if project is not None else None
        resource_values = {
            "id": resource.id,
            "creator_id": resource.creator_id,
            "assignee_id": resource.assignee_id,
            "status": resource.status,
            "project_owner_id": project_owner_id,
        }
    elif isinstance(resource, Notification):
        project_id = resource.activity.project_id
        resource_type = "Notification"
        member_project_id = project_id
        resource_values = {"id": resource.id, "user_id": resource.user_id}
    else:
        resource_type = type(resource).__name__
        resource_values = {}

    is_member = (
        db.scalar(
            visible_project_ids(user).where(ProjectMember.project_id == member_project_id)
        )
        is not None
        if member_project_id is not None
        else False
    )
    context = {
        "subject": {
            "id": user.id,
            "is_member": is_member,
            "is_project_owner": project_owner_id == user.id,
        },
        "resource": resource_values,
        "proposed": {
            key: value
            for key, value in (proposed or {}).items()
            if key in {"assignee_id", "title", "description", "uploader_id"}
            and isinstance(value, (str, int, float, bool, type(None)))
        },
    }
    allowed = evaluate_policy(
        load_policy(settings.authorization_policy_file), resource_type, action, context
    )

    if isinstance(resource, Task) and action == "complete_task" and allowed:
        changes = proposed or {}
        assignee_id = changes.get("assignee_id", resource.assignee_id)
        title = changes.get("title", resource.title)
        description = changes.get("description", resource.description)
        if (
            not assignee_id
            or not isinstance(title, str)
            or not title.strip()
            or not isinstance(description, str)
            or not description.strip()
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Completing a task requires an assignee, title, and description.",
            )

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to perform this action.",
        )


def authorize_task_update(user: User, task: Task, db: Session, changes: dict) -> None:
    authorize(user, "update_task", task, db)
    next_status = changes.get("status", task.status)
    if next_status != task.status:
        project = db.get(Project, task.project_id)
        allowed_transitions = project.workflow_transitions if project else []
        if [task.status, next_status] not in allowed_transitions:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"The project workflow does not allow {task.status} to {next_status}.",
            )
    if changes.get("status", task.status) == "Completed" and any(
        field in changes for field in ("status", "title", "description", "assignee_id")
    ):
        authorize(user, "complete_task", task, db, proposed=changes)
