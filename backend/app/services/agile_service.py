import re
from datetime import date, datetime, timedelta, timezone
from math import ceil

from fastapi import HTTPException
from sqlalchemy import cast, func, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.authorization import authorize, authorize_task_update, visible_project_ids
from app.models import (
    Project,
    ProjectComponent,
    SavedFilter,
    Sprint,
    SprintEvent,
    Task,
    TaskLink,
    User,
)
from app.schemas.schemas import (
    ProjectComponentCreate,
    SavedFilterCreate,
    SprintBurndownPoint,
    SprintBurndownRead,
    SprintCreate,
    SprintRead,
    TaskLinkCreate,
    TaskPage,
)
from app.services.collaboration_service import record_activity

ISSUE_STATUSES = {"Todo", "In Progress", "Completed"}


def _project_or_404(project_id: int, user: User, db: Session, action: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, action, project, db)
    return project


def _task_or_404(task_id: int, user: User, db: Session, action: str = "view_task") -> Task:
    task = db.scalar(
        select(Task)
        .where(Task.id == task_id)
        .options(
            joinedload(Task.project),
            joinedload(Task.creator),
            joinedload(Task.assignee),
            joinedload(Task.parent_task),
        )
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Issue not found.")
    authorize(user, action, task, db)
    return task


def _sprint_or_404(sprint_id: int, user: User, db: Session, action: str = "view_project") -> Sprint:
    sprint = db.get(Sprint, sprint_id)
    if sprint is None:
        raise HTTPException(status_code=404, detail="Sprint not found.")
    _project_or_404(sprint.project_id, user, db, action)
    return sprint


def list_components(project_id: int, user: User, db: Session) -> list[ProjectComponent]:
    _project_or_404(project_id, user, db, "view_project")
    return list(
        db.scalars(
            select(ProjectComponent)
            .where(ProjectComponent.project_id == project_id)
            .order_by(ProjectComponent.name)
        )
    )


def create_component(
    project_id: int, payload: ProjectComponentCreate, user: User, db: Session
) -> ProjectComponent:
    project = _project_or_404(project_id, user, db, "manage_components")
    component = ProjectComponent(
        project_id=project_id,
        name=payload.name,
        description=payload.description.strip(),
    )
    db.add(component)
    try:
        db.flush()
        record_activity(
            db,
            project_id=project_id,
            task_id=None,
            actor=user,
            action="component_created",
            summary=f"added component {component.name}",
        )
        db.commit()
        db.refresh(component)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A component with this name already exists.") from None
    return component


def delete_component(project_id: int, component_id: int, user: User, db: Session) -> None:
    _project_or_404(project_id, user, db, "manage_components")
    component = db.get(ProjectComponent, component_id)
    if component is None or component.project_id != project_id:
        raise HTTPException(status_code=404, detail="Component not found.")
    db.query(Task).filter(Task.component_id == component_id).update(
        {Task.component_id: None}, synchronize_session=False
    )
    db.delete(component)
    record_activity(
        db,
        project_id=project_id,
        task_id=None,
        actor=user,
        action="component_deleted",
        summary=f"removed component {component.name}",
    )
    db.commit()


def list_sprints(project_id: int, user: User, db: Session) -> list[SprintRead]:
    _project_or_404(project_id, user, db, "view_project")
    sprints = list(
        db.scalars(
            select(Sprint)
            .where(Sprint.project_id == project_id)
            .order_by(
                (Sprint.status == "Active").desc(),
                (Sprint.status == "Planned").desc(),
                Sprint.created_at.desc(),
            )
        )
    )
    counts = dict(
        db.execute(
            select(Task.sprint_id, func.count(Task.id))
            .where(Task.sprint_id.in_([sprint.id for sprint in sprints]))
            .group_by(Task.sprint_id)
        ).all()
    ) if sprints else {}
    completed_counts = dict(
        db.execute(
            select(Task.sprint_id, func.count(Task.id))
            .where(
                Task.sprint_id.in_([sprint.id for sprint in sprints]),
                Task.status == "Completed",
            )
            .group_by(Task.sprint_id)
        ).all()
    ) if sprints else {}
    for sprint in sprints:
        sprint.issue_count = counts.get(sprint.id, 0)
        sprint.completed_issue_count = completed_counts.get(sprint.id, 0)
    return sprints


def create_sprint(
    project_id: int, payload: SprintCreate, user: User, db: Session
) -> Sprint:
    _project_or_404(project_id, user, db, "manage_sprints")
    sprint = Sprint(
        project_id=project_id,
        name=payload.name,
        goal=payload.goal.strip(),
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    db.add(sprint)
    record_activity(
        db,
        project_id=project_id,
        task_id=None,
        actor=user,
        action="sprint_created",
        summary=f"created sprint {sprint.name}",
    )
    db.commit()
    db.refresh(sprint)
    sprint.issue_count = 0
    sprint.completed_issue_count = 0
    return sprint


def get_backlog(project_id: int, user: User, db: Session) -> list[Task]:
    _project_or_404(project_id, user, db, "view_project")
    return list(
        db.scalars(
            select(Task)
            .where(
                Task.project_id == project_id,
                Task.sprint_id.is_(None),
                Task.status != "Completed",
            )
            .options(
                joinedload(Task.project),
                joinedload(Task.creator),
                joinedload(Task.assignee),
                joinedload(Task.component),
                joinedload(Task.sprint),
                joinedload(Task.parent_task),
            )
            .order_by(Task.priority.desc(), Task.created_at)
        ).unique()
    )


def get_sprint_issues(sprint_id: int, user: User, db: Session) -> list[Task]:
    sprint = _sprint_or_404(sprint_id, user, db)
    return list(
        db.scalars(
            select(Task)
            .where(Task.sprint_id == sprint.id)
            .options(
                joinedload(Task.project),
                joinedload(Task.creator),
                joinedload(Task.assignee),
                joinedload(Task.component),
                joinedload(Task.sprint),
                joinedload(Task.parent_task),
            )
            .order_by(Task.status, Task.priority.desc(), Task.created_at)
        ).unique()
    )


def _task_work(task: Task, status: str | None = None, points: int | None = None) -> int:
    current_status = status if status is not None else task.status
    if current_status == "Completed":
        return 0
    return points if points is not None else task.story_points if task.story_points is not None else 1


def record_sprint_delta(db: Session, sprint_id: int | None, task_id: int, points_delta: int) -> None:
    if sprint_id is None or points_delta == 0:
        return
    sprint = db.get(Sprint, sprint_id)
    if sprint is not None and sprint.status == "Active":
        db.add(
            SprintEvent(
                sprint_id=sprint_id,
                task_id=task_id,
                points_delta=points_delta,
            )
        )


def start_sprint(sprint_id: int, user: User, db: Session) -> Sprint:
    sprint = _sprint_or_404(sprint_id, user, db, "manage_sprints")
    if sprint.status != "Planned":
        raise HTTPException(status_code=409, detail="Only a planned sprint can be started.")
    active_exists = db.scalar(
        select(Sprint.id).where(
            Sprint.project_id == sprint.project_id,
            Sprint.status == "Active",
        )
    )
    if active_exists is not None:
        raise HTTPException(status_code=409, detail="This project already has an active sprint.")
    sprint.start_date = sprint.start_date or date.today()
    sprint.end_date = sprint.end_date or (sprint.start_date + timedelta(days=14))
    if sprint.end_date <= sprint.start_date:
        raise HTTPException(status_code=400, detail="Sprint end date must be after its start date.")
    tasks = list(db.scalars(select(Task).where(Task.sprint_id == sprint.id)))
    sprint.initial_issue_count = len(tasks)
    sprint.initial_remaining_points = sum(_task_work(task) for task in tasks)
    sprint.started_at = datetime.now(timezone.utc)
    sprint.status = "Active"
    record_activity(
        db,
        project_id=sprint.project_id,
        task_id=None,
        actor=user,
        action="sprint_started",
        summary=f"started sprint {sprint.name}",
    )
    db.commit()
    db.refresh(sprint)
    return sprint


def complete_sprint(sprint_id: int, user: User, db: Session) -> Sprint:
    sprint = _sprint_or_404(sprint_id, user, db, "manage_sprints")
    if sprint.status != "Active":
        raise HTTPException(status_code=409, detail="Only an active sprint can be completed.")
    tasks = list(
        db.scalars(
            select(Task).where(Task.sprint_id == sprint.id, Task.status != "Completed")
        )
    )
    for task in tasks:
        record_sprint_delta(db, sprint.id, task.id, -_task_work(task))
        task.sprint_id = None
    sprint.status = "Completed"
    sprint.completed_at = datetime.now(timezone.utc)
    record_activity(
        db,
        project_id=sprint.project_id,
        task_id=None,
        actor=user,
        action="sprint_completed",
        summary=f"completed sprint {sprint.name}; moved {len(tasks)} incomplete issue(s) to the backlog",
    )
    db.commit()
    db.refresh(sprint)
    return sprint


def get_sprint_burndown(sprint_id: int, user: User, db: Session) -> SprintBurndownRead:
    sprint = _sprint_or_404(sprint_id, user, db)
    if sprint.started_at is None or sprint.start_date is None or sprint.end_date is None:
        raise HTTPException(status_code=409, detail="Start the sprint before viewing its burndown.")
    today = date.today()
    final_day = min(sprint.end_date, sprint.completed_at.date() if sprint.completed_at else today)
    total_days = max((sprint.end_date - sprint.start_date).days, 1)
    events = list(
        db.scalars(
            select(SprintEvent)
            .where(SprintEvent.sprint_id == sprint.id)
            .order_by(SprintEvent.created_at)
        )
    )
    points = []
    current_day = sprint.start_date
    while current_day <= final_day:
        cumulative_change = sum(
            event.points_delta
            for event in events
            if event.created_at.date() <= current_day
        )
        elapsed = (current_day - sprint.start_date).days
        points.append(
            SprintBurndownPoint(
                date=current_day,
                ideal_remaining_points=round(
                    sprint.initial_remaining_points
                    * max(0.0, 1 - elapsed / total_days),
                    2,
                ),
                actual_remaining_points=max(
                    0, sprint.initial_remaining_points + cumulative_change
                ),
            )
        )
        current_day += timedelta(days=1)
    return SprintBurndownRead(
        sprint_id=sprint.id,
        initial_remaining_points=sprint.initial_remaining_points,
        points=points,
    )


def add_task_link(
    task_id: int, payload: TaskLinkCreate, user: User, db: Session
) -> TaskLink:
    source = _task_or_404(task_id, user, db, "manage_task_links")
    if payload.target_task_id is not None:
        target = _task_or_404(payload.target_task_id, user, db)
    else:
        target = db.scalar(
            select(Task).where(
                Task.project_id == source.project_id,
                Task.issue_key == payload.target_issue_key,
            )
        )
        if target is None:
            raise HTTPException(status_code=404, detail="Target issue not found in this project.")
        authorize(user, "view_task", target, db)
    if source.project_id != target.project_id:
        raise HTTPException(status_code=400, detail="Linked issues must belong to the same project.")
    if source.id == target.id:
        raise HTTPException(status_code=400, detail="An issue cannot be linked to itself.")
    link = TaskLink(
        source_task_id=source.id,
        target_task_id=target.id,
        link_type=payload.link_type,
        created_by_id=user.id,
    )
    db.add(link)
    try:
        db.flush()
        record_activity(
            db,
            project_id=source.project_id,
            task_id=source.id,
            actor=user,
            action="issue_linked",
            summary=f"linked {source.issue_key} to {target.issue_key} ({link.link_type})",
        )
        db.commit()
        db.refresh(link)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This issue link already exists.") from None
    return link


def list_task_links(task_id: int, user: User, db: Session) -> list[TaskLink]:
    task = _task_or_404(task_id, user, db)
    return list(
        db.scalars(
            select(TaskLink)
            .where(or_(TaskLink.source_task_id == task.id, TaskLink.target_task_id == task.id))
            .options(
                joinedload(TaskLink.source),
                joinedload(TaskLink.target),
            )
            .order_by(TaskLink.created_at.desc())
        ).unique()
    )


def delete_task_link(link_id: int, user: User, db: Session) -> None:
    link = db.scalar(
        select(TaskLink)
        .where(TaskLink.id == link_id)
        .options(joinedload(TaskLink.source))
    )
    if link is None:
        raise HTTPException(status_code=404, detail="Issue link not found.")
    authorize(user, "manage_task_links", link.source, db)
    project_id = link.source.project_id
    task_id = link.source_task_id
    db.delete(link)
    record_activity(
        db,
        project_id=project_id,
        task_id=task_id,
        actor=user,
        action="issue_link_removed",
        summary="removed an issue link",
    )
    db.commit()


def _split_jql_conditions(query: str) -> list[str]:
    conditions = []
    buffer = []
    quote = None
    depth = 0
    i = 0
    while i < len(query):
        character = query[i]
        if quote:
            if character == quote and (i == 0 or query[i - 1] != "\\"):
                quote = None
        elif character in {"'", '"'}:
            quote = character
        elif character == "(":
            depth += 1
        elif character == ")":
            depth -= 1
            if depth < 0:
                raise HTTPException(status_code=422, detail="Invalid issue-search query.")
        if (
            not quote
            and depth == 0
            and query[i : i + 5].upper() == " AND "
        ):
            conditions.append("".join(buffer).strip())
            buffer = []
            i += 5
            continue
        buffer.append(character)
        i += 1
    if quote or depth != 0:
        raise HTTPException(status_code=422, detail="Invalid issue-search query.")
    conditions.append("".join(buffer).strip())
    return [condition for condition in conditions if condition]


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        return value[1:-1].replace("\\'", "'").replace('\\"', '"')
    return value


def _parse_values(operator: str, raw_value: str) -> list[str]:
    if operator.upper() != "IN":
        return [_unquote(raw_value)]
    if not (raw_value.startswith("(") and raw_value.endswith(")")):
        raise HTTPException(status_code=422, detail="IN requires a parenthesized value list.")
    values = []
    current = []
    quote = None
    for character in raw_value[1:-1]:
        if quote:
            if character == quote:
                quote = None
        elif character in {"'", '"'}:
            quote = character
        if character == "," and quote is None:
            values.append(_unquote("".join(current)))
            current = []
        else:
            current.append(character)
    if quote:
        raise HTTPException(status_code=422, detail="Invalid issue-search query.")
    values.append(_unquote("".join(current)))
    return [value.strip() for value in values if value.strip()]


def _jql_filters(query: str, user: User, db: Session):
    order_field = "updated"
    order_desc = True
    order_match = re.search(
        r"\s+ORDER\s+BY\s+([A-Za-z]+)(?:\s+(ASC|DESC))?\s*$",
        query,
        flags=re.IGNORECASE,
    )
    if order_match:
        order_field = re.sub(r"\s+", "", order_match.group(1)).lower()
        order_desc = (order_match.group(2) or "ASC").upper() == "DESC"
        query = query[: order_match.start()].strip()
    supported_order_fields = {
        "updated": Task.updated_at,
        "created": Task.created_at,
        "duedate": Task.due_date,
        "priority": Task.priority,
        "summary": Task.title,
        "key": Task.issue_key,
    }
    if order_field not in supported_order_fields:
        raise HTTPException(status_code=422, detail=f"Unsupported ORDER BY field: {order_field}.")

    filters = [Task.project_id.in_(visible_project_ids(user))]
    for condition in _split_jql_conditions(query):
        match = re.fullmatch(
            r"([A-Za-z][A-Za-z ]*?)\s*(=|!=|~|\bIN\b)\s*(.+)",
            condition,
            flags=re.IGNORECASE,
        )
        if not match:
            raise HTTPException(status_code=422, detail=f"Unsupported issue-search clause: {condition}.")
        field = re.sub(r"\s+", "", match.group(1)).lower()
        operator = match.group(2).upper()
        values = _parse_values(operator, match.group(3).strip())
        if not values:
            raise HTTPException(status_code=422, detail="Issue-search values cannot be empty.")
        if field in {"project", "projectkey"}:
            project_ids = list(
                db.scalars(
                    select(Project.id).where(
                        Project.key.in_([value.upper() for value in values])
                    )
                )
            )
            if operator == "!=":
                filters.append(Task.project_id.not_in(project_ids))
            else:
                filters.append(Task.project_id.in_(project_ids))
        elif field == "status":
            if any(value not in ISSUE_STATUSES for value in values):
                raise HTTPException(status_code=422, detail="Unsupported status in issue-search query.")
            expression = Task.status.in_(values)
            filters.append(~expression if operator == "!=" else expression)
        elif field == "priority":
            if any(value not in {"Low", "Medium", "High"} for value in values):
                raise HTTPException(status_code=422, detail="Unsupported priority in issue-search query.")
            expression = Task.priority.in_(values)
            filters.append(~expression if operator == "!=" else expression)
        elif field in {"issuetype", "type"}:
            if any(value not in {"Task", "Bug", "Story", "Epic", "Sub-task"} for value in values):
                raise HTTPException(status_code=422, detail="Unsupported issue type in issue-search query.")
            expression = Task.issue_type.in_(values)
            filters.append(~expression if operator == "!=" else expression)
        elif field == "assignee":
            if len(values) != 1 or operator not in {"=", "!="}:
                raise HTTPException(status_code=422, detail="Assignee supports one equality value.")
            value = values[0]
            if value.lower() in {"currentuser()", "currentuser"}:
                expression = Task.assignee_id == user.id
            elif value.lower() in {"empty", "unassigned"}:
                expression = Task.assignee_id.is_(None)
            else:
                matching_user_ids = list(
                    db.scalars(select(User.id).where(func.lower(User.email) == value.lower()))
                )
                expression = Task.assignee_id.in_(matching_user_ids)
            filters.append(~expression if operator == "!=" else expression)
        elif field in {"component", "sprint"}:
            if operator not in {"=", "!=", "IN"}:
                raise HTTPException(status_code=422, detail=f"{field} supports equality or IN.")
            entity = ProjectComponent if field == "component" else Sprint
            matching_ids = list(
                db.scalars(
                    select(entity.id)
                    .join(Project, Project.id == entity.project_id)
                    .where(
                        entity.name.in_(values),
                        Project.id.in_(visible_project_ids(user)),
                    )
                )
            )
            task_column = Task.component_id if field == "component" else Task.sprint_id
            expression = task_column.in_(matching_ids)
            filters.append(~expression if operator == "!=" else expression)
        elif field == "labels":
            if operator not in {"=", "IN", "!="}:
                raise HTTPException(status_code=422, detail="Labels support equality or IN.")
            if db.bind.dialect.name == "sqlite":
                json_labels = func.json_each(Task.labels).table_valued("value").alias("task_labels")
                expression = (
                    select(1)
                    .select_from(json_labels)
                    .where(json_labels.c.value.in_(values))
                    .correlate(Task)
                    .exists()
                )
            elif db.bind.dialect.name == "postgresql":
                expression = cast(Task.labels, JSONB).contains(values)
            else:
                raise HTTPException(
                    status_code=422,
                    detail="Label search is supported with the configured PostgreSQL or SQLite database.",
                )
            filters.append(~expression if operator == "!=" else expression)
        elif field in {"text", "summary"} and operator == "~":
            pattern = f"%{values[0]}%"
            expression = (
                Task.title.ilike(pattern)
                if field == "summary"
                else or_(Task.title.ilike(pattern), Task.description.ilike(pattern))
            )
            filters.append(expression)
        elif field == "key" and operator in {"=", "IN", "!="}:
            expression = Task.issue_key.in_([value.upper() for value in values])
            filters.append(~expression if operator == "!=" else expression)
        else:
            raise HTTPException(status_code=422, detail=f"Unsupported issue-search field or operator: {field}.")
    return filters, supported_order_fields[order_field], order_desc


def search_issues(
    query: str,
    user: User,
    db: Session,
    *,
    page: int = 1,
    page_size: int = 25,
) -> TaskPage:
    if len(query) > 1000:
        raise HTTPException(status_code=422, detail="Issue-search query is too long.")
    filters, order_column, descending = _jql_filters(query.strip(), user, db)
    status_counts = {
        status_name: count
        for status_name, count in db.execute(
            select(Task.status, func.count(Task.id)).where(*filters).group_by(Task.status)
        )
    }
    for status_name in ISSUE_STATUSES:
        status_counts.setdefault(status_name, 0)
    total = db.scalar(select(func.count(Task.id)).where(*filters)) or 0
    order_column = order_column.desc() if descending else order_column.asc()
    items = list(
        db.scalars(
            select(Task)
            .where(*filters)
            .options(
                joinedload(Task.project),
                joinedload(Task.creator),
                joinedload(Task.assignee),
                joinedload(Task.component),
                joinedload(Task.sprint),
                joinedload(Task.parent_task),
            )
            .order_by(order_column, Task.id.desc())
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


def list_saved_filters(user: User, db: Session) -> list[SavedFilter]:
    return list(
        db.scalars(
            select(SavedFilter)
            .where(SavedFilter.user_id == user.id)
            .order_by(SavedFilter.updated_at.desc())
        )
    )


def create_saved_filter(
    payload: SavedFilterCreate, user: User, db: Session
) -> SavedFilter:
    search_issues(payload.jql, user, db, page=1, page_size=1)
    saved_filter = SavedFilter(user_id=user.id, name=payload.name, jql=payload.jql)
    authorize(user, "view_saved_filter", saved_filter, db)
    db.add(saved_filter)
    try:
        db.commit()
        db.refresh(saved_filter)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A saved filter with this name already exists.") from None
    return saved_filter


def delete_saved_filter(filter_id: int, user: User, db: Session) -> None:
    saved_filter = db.get(SavedFilter, filter_id)
    if saved_filter is None:
        raise HTTPException(status_code=404, detail="Saved filter not found.")
    authorize(user, "delete_saved_filter", saved_filter, db)
    db.delete(saved_filter)
    db.commit()
