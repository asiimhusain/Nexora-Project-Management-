from math import ceil

from fastapi import HTTPException
from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.authorization import authorize, authorize_task_update, visible_project_ids
from app.models import (
    Project,
    ProjectActivity,
    ProjectComponent,
    ProjectMember,
    Sprint,
    Task,
    User,
)
from app.schemas.schemas import TaskCreate, TaskPage, TaskUpdate
from app.services.agile_service import record_sprint_delta
from app.services.collaboration_service import record_activity


def _validate_assignee(db: Session, project_id: int, assignee_id: int | None) -> None:
    if assignee_id is not None and db.get(ProjectMember, (project_id, assignee_id)) is None:
        raise HTTPException(status_code=400, detail="Assignee must be a member of this project.")


def _validate_component(db: Session, project_id: int, component_id: int | None) -> None:
    if component_id is None:
        return
    component = db.get(ProjectComponent, component_id)
    if component is None or component.project_id != project_id:
        raise HTTPException(status_code=400, detail="Component must belong to this project.")


def _validate_sprint(db: Session, project_id: int, sprint_id: int | None) -> None:
    if sprint_id is None:
        return
    sprint = db.get(Sprint, sprint_id)
    if sprint is None or sprint.project_id != project_id:
        raise HTTPException(status_code=400, detail="Sprint must belong to this project.")
    if sprint.status == "Completed":
        raise HTTPException(status_code=400, detail="Issues cannot be added to a completed sprint.")


def _validate_parent_task(
    db: Session,
    project_id: int,
    issue_type: str,
    parent_task_id: int | None,
    task_id: int | None = None,
) -> None:
    if issue_type != "Sub-task":
        if parent_task_id is not None:
            raise HTTPException(status_code=400, detail="Only sub-tasks can have a parent issue.")
        return
    if parent_task_id is None:
        raise HTTPException(status_code=400, detail="A sub-task must have a parent issue.")
    if parent_task_id == task_id:
        raise HTTPException(status_code=400, detail="An issue cannot be its own parent.")
    parent = db.get(Task, parent_task_id)
    if parent is None or parent.project_id != project_id:
        raise HTTPException(status_code=400, detail="The parent issue must belong to this project.")
    if parent.issue_type == "Sub-task" or parent.parent_task_id is not None:
        raise HTTPException(status_code=400, detail="A sub-task cannot be a parent issue.")
    if task_id is not None and db.scalar(
        select(Task.id).where(Task.parent_task_id == task_id).limit(1)
    ) is not None:
        raise HTTPException(status_code=400, detail="An issue with sub-tasks cannot become a sub-task.")


def _remaining_work(status: str, story_points: int | None) -> int:
    if status == "Completed":
        return 0
    return story_points if story_points is not None else 1


def create_task(payload: TaskCreate, user: User, db: Session) -> Task:
    project = db.get(Project, payload.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "create_task", project, db)
    _validate_assignee(db, project.id, payload.assignee_id)
    _validate_component(db, project.id, payload.component_id)
    _validate_sprint(db, project.id, payload.sprint_id)
    _validate_parent_task(db, project.id, payload.issue_type, payload.parent_task_id)

    task = Task(**payload.model_dump(), creator_id=user.id)
    db.add(task)
    db.flush()
    task.issue_key = f"{project.key}-{task.id}"
    record_sprint_delta(
        db,
        task.sprint_id,
        task.id,
        _remaining_work(task.status, task.story_points),
    )
    record_activity(
        db,
        project_id=project.id,
        task_id=task.id,
        actor=user,
        action="task_created",
        summary=f"created {task.title}",
    )
    db.commit()
    return db.scalar(
        select(Task)
        .where(Task.id == task.id)
        .options(
            joinedload(Task.creator),
            joinedload(Task.assignee),
            joinedload(Task.project),
            joinedload(Task.component),
            joinedload(Task.sprint),
            joinedload(Task.parent_task),
        )
    )


def list_tasks(
    user: User,
    db: Session,
    *,
    project_id: int | None,
    search: str | None,
    task_status: str | None,
    priority: str | None,
    page: int,
    page_size: int,
    mine: bool = False,
    sort_by: str = "updated_at",
    sort_order: str = "desc",
) -> TaskPage:
    filters = [Task.project_id.in_(visible_project_ids(user))]
    if mine:
        filters.append(or_(Task.assignee_id == user.id, Task.creator_id == user.id))
    if project_id is not None:
        project = db.get(Project, project_id)
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found.")
        authorize(user, "view_project", project, db)
        filters.append(Task.project_id == project_id)
    if task_status is not None:
        if task_status not in {"Todo", "In Progress", "Completed"}:
            raise HTTPException(status_code=422, detail="Unsupported task status.")
    if priority is not None:
        if priority not in {"Low", "Medium", "High"}:
            raise HTTPException(status_code=422, detail="Unsupported task priority.")
        filters.append(Task.priority == priority)
    if search:
        term = f"%{search.strip()}%"
        filters.append(or_(Task.title.ilike(term), Task.description.ilike(term)))

    status_counts = {
        status_name: count
        for status_name, count in db.execute(
            select(Task.status, func.count(Task.id)).where(*filters).group_by(Task.status)
        )
    }
    for status_name in ("Todo", "In Progress", "Completed"):
        status_counts.setdefault(status_name, 0)
    if task_status is not None:
        filters.append(Task.status == task_status)

    total = db.scalar(select(func.count(Task.id)).where(*filters)) or 0
    sort_columns = {
        "updated_at": Task.updated_at,
        "created_at": Task.created_at,
        "due_date": Task.due_date,
        "priority": case(
            (Task.priority == "High", 0),
            (Task.priority == "Medium", 1),
            else_=2,
        ),
        "title": Task.title,
    }
    sort_column = sort_columns[sort_by]
    sort_column = sort_column.asc() if sort_order == "asc" else sort_column.desc()
    items = list(
        db.scalars(
            select(Task)
            .where(*filters)
            .options(
                joinedload(Task.creator),
                joinedload(Task.assignee),
                joinedload(Task.project),
                joinedload(Task.component),
                joinedload(Task.sprint),
                joinedload(Task.parent_task),
            )
            .order_by(sort_column, Task.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).unique()
    )
    return TaskPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size),
        status_counts=status_counts,
    )


def get_task(task_id: int, user: User, db: Session) -> Task:
    task = db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .options(
            joinedload(Task.creator),
            joinedload(Task.assignee),
            joinedload(Task.project),
            joinedload(Task.component),
            joinedload(Task.sprint),
            joinedload(Task.parent_task),
        )
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    authorize(user, "view_task", task, db)
    return task


def update_task(task_id: int, payload: TaskUpdate, user: User, db: Session) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    changes = payload.model_dump(exclude_unset=True)
    authorize_task_update(user, task, db, changes)
    _validate_parent_task(
        db,
        task.project_id,
        changes.get("issue_type", task.issue_type),
        changes.get("parent_task_id", task.parent_task_id),
        task.id,
    )
    if "assignee_id" in changes:
        _validate_assignee(db, task.project_id, changes["assignee_id"])
    if "component_id" in changes:
        _validate_component(db, task.project_id, changes["component_id"])
    if "sprint_id" in changes:
        _validate_sprint(db, task.project_id, changes["sprint_id"])
    previous_status = task.status
    previous_assignee_id = task.assignee_id
    previous_labels = task.labels
    previous_sprint_id = task.sprint_id
    previous_story_points = task.story_points
    for field, value in changes.items():
        setattr(
            task,
            field,
            value.strip() if isinstance(value, str) and field in {"title", "description"} else value,
        )
    old_work = _remaining_work(previous_status, previous_story_points)
    new_work = _remaining_work(task.status, task.story_points)
    if previous_sprint_id != task.sprint_id:
        record_sprint_delta(db, previous_sprint_id, task.id, -old_work)
        record_sprint_delta(db, task.sprint_id, task.id, new_work)
    else:
        record_sprint_delta(db, task.sprint_id, task.id, new_work - old_work)
    if changes:
        if task.status != previous_status:
            action = "task_status"
            summary = f"moved {task.title} from {previous_status} to {task.status}"
        elif task.assignee_id != previous_assignee_id:
            action = "task_assigned"
            summary = f"updated the assignee on {task.title}"
        elif task.labels != previous_labels:
            action = "task_labels"
            summary = f"updated labels on {task.title}"
        else:
            action = "task_updated"
            summary = f"updated {task.title}"
        record_activity(
            db,
            project_id=task.project_id,
            task_id=task.id,
            actor=user,
            action=action,
            summary=summary,
        )
    db.commit()
    return db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .options(
            joinedload(Task.creator),
            joinedload(Task.assignee),
            joinedload(Task.project),
            joinedload(Task.component),
            joinedload(Task.sprint),
            joinedload(Task.parent_task),
        )
    )


def delete_task(task_id: int, user: User, db: Session) -> None:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    authorize(user, "delete_task", task, db)
    if db.scalar(select(Task.id).where(Task.parent_task_id == task.id).limit(1)) is not None:
        raise HTTPException(
            status_code=409,
            detail="Delete or reparent this issue's sub-tasks before deleting it.",
        )
    project_id = task.project_id
    title = task.title
    record_sprint_delta(
        db,
        task.sprint_id,
        task.id,
        -_remaining_work(task.status, task.story_points),
    )
    db.delete(task)
    db.flush()
    db.execute(
        ProjectActivity.__table__.update()
        .where(ProjectActivity.task_id == task_id)
        .values(task_id=None)
    )
    record_activity(
        db,
        project_id=project_id,
        task_id=None,
        actor=user,
        action="task_deleted",
        summary=f"deleted {title}",
    )
    db.commit()
