from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.db.session import get_db
from app.models import ProjectComponent, SavedFilter, Sprint, Task, TaskLink, User
from app.schemas.schemas import (
    ProjectComponentCreate,
    ProjectComponentRead,
    SavedFilterCreate,
    SavedFilterRead,
    SprintBurndownRead,
    SprintCreate,
    SprintRead,
    TaskLinkCreate,
    TaskLinkRead,
    TaskPage,
    TaskRead,
)
from app.services import agile_service

router = APIRouter(prefix="/api", tags=["agile"])


@router.get("/projects/{project_id}/components", response_model=list[ProjectComponentRead])
def list_components(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ProjectComponent]:
    return agile_service.list_components(project_id, current_user, db)


@router.post(
    "/projects/{project_id}/components",
    response_model=ProjectComponentRead,
    status_code=status.HTTP_201_CREATED,
)
def create_component(
    project_id: int,
    payload: ProjectComponentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProjectComponent:
    return agile_service.create_component(project_id, payload, current_user, db)


@router.delete(
    "/projects/{project_id}/components/{component_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_component(
    project_id: int,
    component_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    agile_service.delete_component(project_id, component_id, current_user, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/projects/{project_id}/sprints", response_model=list[SprintRead])
def list_sprints(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SprintRead]:
    return agile_service.list_sprints(project_id, current_user, db)


@router.post(
    "/projects/{project_id}/sprints",
    response_model=SprintRead,
    status_code=status.HTTP_201_CREATED,
)
def create_sprint(
    project_id: int,
    payload: SprintCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Sprint:
    return agile_service.create_sprint(project_id, payload, current_user, db)


@router.get("/projects/{project_id}/backlog", response_model=list[TaskRead])
def get_backlog(
    project_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Task]:
    return agile_service.get_backlog(project_id, current_user, db)


@router.get("/sprints/{sprint_id}/issues", response_model=list[TaskRead])
def get_sprint_issues(
    sprint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[Task]:
    return agile_service.get_sprint_issues(sprint_id, current_user, db)


@router.post("/sprints/{sprint_id}/start", response_model=SprintRead)
def start_sprint(
    sprint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Sprint:
    return agile_service.start_sprint(sprint_id, current_user, db)


@router.post("/sprints/{sprint_id}/complete", response_model=SprintRead)
def complete_sprint(
    sprint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Sprint:
    return agile_service.complete_sprint(sprint_id, current_user, db)


@router.get("/sprints/{sprint_id}/burndown", response_model=SprintBurndownRead)
def get_sprint_burndown(
    sprint_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SprintBurndownRead:
    return agile_service.get_sprint_burndown(sprint_id, current_user, db)


@router.get("/issues/search", response_model=TaskPage)
def search_issues(
    jql: str = Query(default="", max_length=1000),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskPage:
    return agile_service.search_issues(
        jql, current_user, db, page=page, page_size=page_size
    )


@router.get("/filters", response_model=list[SavedFilterRead])
def list_saved_filters(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SavedFilter]:
    return agile_service.list_saved_filters(current_user, db)


@router.post(
    "/filters",
    response_model=SavedFilterRead,
    status_code=status.HTTP_201_CREATED,
)
def create_saved_filter(
    payload: SavedFilterCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SavedFilter:
    return agile_service.create_saved_filter(payload, current_user, db)


@router.delete("/filters/{filter_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_filter(
    filter_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    agile_service.delete_saved_filter(filter_id, current_user, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/tasks/{task_id}/links", response_model=list[TaskLinkRead])
def list_task_links(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskLink]:
    return agile_service.list_task_links(task_id, current_user, db)


@router.post(
    "/tasks/{task_id}/links",
    response_model=TaskLinkRead,
    status_code=status.HTTP_201_CREATED,
)
def add_task_link(
    task_id: int,
    payload: TaskLinkCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TaskLink:
    return agile_service.add_task_link(task_id, payload, current_user, db)


@router.delete("/task-links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task_link(
    link_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    agile_service.delete_task_link(link_id, current_user, db)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
