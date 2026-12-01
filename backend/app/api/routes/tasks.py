from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models import Task, User
from app.schemas.schemas import TaskCreate, TaskPage, TaskRead, TaskUpdate
from app.services import task_service

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Task:
    return task_service.create_task(payload, current_user, db)


@router.get("", response_model=TaskPage)
def list_tasks(
    project_id: int | None = None,
    search: str | None = Query(default=None, max_length=200),
    task_status: str | None = Query(default=None, alias="status"),
    priority: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskPage:
    return task_service.list_tasks(
        current_user,
        db,
        project_id=project_id,
        search=search,
        task_status=task_status,
        priority=priority,
        page=page,
        page_size=page_size,
    )


@router.get("/{task_id}", response_model=TaskRead)
def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Task:
    return task_service.get_task(task_id, current_user, db)


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(
    task_id: int,
    payload: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Task:
    return task_service.update_task(task_id, payload, current_user, db)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    task_service.delete_task(task_id, current_user, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
