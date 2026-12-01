from math import ceil

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.authorization import authorize, authorize_task_update, visible_project_ids
from app.models import Project, ProjectMember, Task, User
from app.schemas.schemas import TaskCreate, TaskPage, TaskUpdate


def _validate_assignee(db: Session, project_id: int, assignee_id: int | None) -> None:
    if assignee_id is not None and db.get(ProjectMember, (project_id, assignee_id)) is None:
        raise HTTPException(status_code=400, detail="Assignee must be a member of this project.")


def create_task(payload: TaskCreate, user: User, db: Session) -> Task:
    project = db.get(Project, payload.project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "create_task", project, db)
    _validate_assignee(db, project.id, payload.assignee_id)

    task = Task(**payload.model_dump(), creator_id=user.id)
    db.add(task)
    db.commit()
    return db.scalar(
        select(Task)
        .where(Task.id == task.id)
        .options(joinedload(Task.creator), joinedload(Task.assignee))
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
) -> TaskPage:
    filters = [Task.project_id.in_(visible_project_ids(user))]
    if project_id is not None:
        project = db.get(Project, project_id)
        if project is None:
            raise HTTPException(status_code=404, detail="Project not found.")
        authorize(user, "view_project", project, db)
        filters.append(Task.project_id == project_id)
    if task_status is not None:
        if task_status not in {"Todo", "In Progress", "Completed"}:
            raise HTTPException(status_code=422, detail="Unsupported task status.")
        filters.append(Task.status == task_status)
    if priority is not None:
        if priority not in {"Low", "Medium", "High"}:
            raise HTTPException(status_code=422, detail="Unsupported task priority.")
        filters.append(Task.priority == priority)
    if search:
        term = f"%{search.strip()}%"
        filters.append(or_(Task.title.ilike(term), Task.description.ilike(term)))

    total = db.scalar(select(func.count(Task.id)).where(*filters)) or 0
    items = list(
        db.scalars(
            select(Task)
            .where(*filters)
            .options(joinedload(Task.creator), joinedload(Task.assignee))
            .order_by(Task.updated_at.desc(), Task.id.desc())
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
    )


def get_task(task_id: int, user: User, db: Session) -> Task:
    task = db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .options(joinedload(Task.creator), joinedload(Task.assignee))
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
    if "assignee_id" in changes:
        _validate_assignee(db, task.project_id, changes["assignee_id"])
    for field, value in changes.items():
        setattr(
            task,
            field,
            value.strip() if isinstance(value, str) and field in {"title", "description"} else value,
        )
    db.commit()
    return db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .options(joinedload(Task.creator), joinedload(Task.assignee))
    )


def delete_task(task_id: int, user: User, db: Session) -> None:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    authorize(user, "delete_task", task, db)
    db.delete(task)
    db.commit()
