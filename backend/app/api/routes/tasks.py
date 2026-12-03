from typing import Literal

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models import Task, User
from app.schemas.schemas import (
    AttachmentRead,
    ChecklistCreate,
    ChecklistRead,
    ChecklistUpdate,
    TaskCommentCreate,
    TaskCommentRead,
    TaskCreate,
    TaskPage,
    TaskRead,
    TaskUpdate,
)
from app.services import collaboration_service, task_service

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
    sort_by: Literal["updated_at", "created_at", "due_date", "priority", "title"] = "updated_at",
    sort_order: Literal["asc", "desc"] = "desc",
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
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/mine", response_model=TaskPage)
def list_my_tasks(
    search: str | None = Query(default=None, max_length=200),
    task_status: str | None = Query(default=None, alias="status"),
    priority: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    sort_by: Literal["updated_at", "created_at", "due_date", "priority", "title"] = "updated_at",
    sort_order: Literal["asc", "desc"] = "desc",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskPage:
    return task_service.list_tasks(
        current_user,
        db,
        project_id=None,
        search=search,
        task_status=task_status,
        priority=priority,
        page=page,
        page_size=page_size,
        mine=True,
        sort_by=sort_by,
        sort_order=sort_order,
    )


@router.get("/{task_id}/comments", response_model=list[TaskCommentRead])
def list_comments(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list:
    return collaboration_service.list_comments(task_id, current_user, db)


@router.post(
    "/{task_id}/comments",
    response_model=TaskCommentRead,
    status_code=status.HTTP_201_CREATED,
)
def add_comment(
    task_id: int,
    payload: TaskCommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return collaboration_service.add_comment(task_id, payload, current_user, db)


@router.get("/{task_id}/checklist", response_model=list[ChecklistRead])
def list_checklist(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list:
    return collaboration_service.list_checklist(task_id, current_user, db)


@router.post(
    "/{task_id}/checklist",
    response_model=ChecklistRead,
    status_code=status.HTTP_201_CREATED,
)
def add_checklist_item(
    task_id: int,
    payload: ChecklistCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return collaboration_service.add_checklist_item(task_id, payload, current_user, db)


@router.patch("/{task_id}/checklist/{item_id}", response_model=ChecklistRead)
def update_checklist_item(
    task_id: int,
    item_id: int,
    payload: ChecklistUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return collaboration_service.update_checklist_item(
        task_id, item_id, payload, current_user, db
    )


@router.delete("/{task_id}/checklist/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_checklist_item(
    task_id: int,
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    collaboration_service.delete_checklist_item(task_id, item_id, current_user, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{task_id}/attachments", response_model=list[AttachmentRead])
def list_attachments(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list:
    return collaboration_service.list_attachments(task_id, current_user, db)


@router.post(
    "/{task_id}/attachments",
    response_model=AttachmentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_attachment(
    task_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await collaboration_service.add_attachment(task_id, file, current_user, db)


@router.get("/{task_id}/attachments/{attachment_id}/download")
def download_attachment(
    task_id: int,
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return collaboration_service.download_attachment(task_id, attachment_id, current_user, db)


@router.delete(
    "/{task_id}/attachments/{attachment_id}", status_code=status.HTTP_204_NO_CONTENT
)
def delete_attachment(
    task_id: int,
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    collaboration_service.delete_attachment(task_id, attachment_id, current_user, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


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
