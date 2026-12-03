from fastapi import HTTPException
from sqlalchemy import case, distinct, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.authorization import authorize, visible_project_ids
from app.models import Project, ProjectActivity, ProjectMember, Task, User
from app.schemas.schemas import MemberCreate, ProjectCreate, ProjectMetrics, ProjectUpdate
from app.services.collaboration_service import record_activity


def _project_key(name: str, db: Session, project_id: int) -> str:
    words = [word for word in name.upper().split() if word.isalnum()]
    base = "".join(word[0] for word in words)[:6] if len(words) > 1 else "".join(
        character for character in name.upper() if character.isalnum()
    )[:4]
    base = base or "PROJ"
    candidate = base
    suffix = 2
    while db.scalar(select(Project.id).where(Project.key == candidate, Project.id != project_id)):
        suffix_text = str(suffix)
        candidate = f"{base[:12 - len(suffix_text)]}{suffix_text}"
        suffix += 1
    return candidate


def _attach_metrics(project: Project, db: Session) -> Project:
    counts = dict(
        db.execute(
            select(Task.status, func.count(Task.id))
            .where(Task.project_id == project.id)
            .group_by(Task.status)
        ).all()
    )
    total = sum(counts.values())
    completed = counts.get("Completed", 0)
    project.task_count = total
    project.completed_task_count = completed
    project.completion_percent = round(completed / total * 100) if total else 0
    return project


def create_project(payload: ProjectCreate, user: User, db: Session) -> Project:
    project = Project(
        name=payload.name,
        description=payload.description.strip(),
        board_mode=payload.board_mode,
        owner_id=user.id,
    )
    project.memberships.append(ProjectMember(user_id=user.id))
    db.add(project)
    db.flush()
    project.key = _project_key(project.name, db, project.id)
    record_activity(
        db,
        project_id=project.id,
        task_id=None,
        actor=user,
        action="project_created",
        summary=f"created project {project.name}",
    )
    db.commit()
    db.refresh(project)
    return _attach_metrics(project, db)


def list_projects(user: User, db: Session) -> list[Project]:
    projects = []
    rows = db.execute(
        select(
            Project,
            func.count(distinct(Task.id)),
            func.count(distinct(case((Task.status == "Completed", Task.id)))),
        )
        .outerjoin(Task, Task.project_id == Project.id)
        .where(Project.id.in_(visible_project_ids(user)))
        .options(joinedload(Project.owner), joinedload(Project.members))
        .group_by(Project.id)
        .order_by(Project.updated_at.desc())
    ).unique()
    for project, total, completed in rows:
        project.task_count = total
        project.completed_task_count = completed
        project.completion_percent = round(completed / total * 100) if total else 0
        projects.append(project)
    return projects


def get_project(project_id: int, user: User, db: Session) -> Project:
    project = db.scalar(
        select(Project)
        .where(Project.id == project_id)
        .options(joinedload(Project.owner), selectinload(Project.members))
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "view_project", project, db)
    return _attach_metrics(project, db)


def update_project(project_id: int, payload: ProjectUpdate, user: User, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "update_project", project, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, field, value.strip() if isinstance(value, str) else value)
    record_activity(
        db,
        project_id=project.id,
        task_id=None,
        actor=user,
        action="project_updated",
        summary=f"updated project {project.name}",
    )
    db.commit()
    updated = db.scalar(
        select(Project)
        .where(Project.id == project_id)
        .options(joinedload(Project.owner), selectinload(Project.members))
    )
    return _attach_metrics(updated, db)


def delete_project(project_id: int, user: User, db: Session) -> None:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "delete_project", project, db)
    db.delete(project)
    db.commit()


def add_member(project_id: int, payload: MemberCreate, user: User, db: Session) -> User:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "manage_members", project, db)
    member = db.scalar(select(User).where(User.email == str(payload.email)))
    if member is None:
        raise HTTPException(status_code=404, detail="No account exists for this email.")
    if db.get(ProjectMember, (project_id, member.id)) is not None:
        raise HTTPException(status_code=409, detail="This user is already a project member.")
    db.add(ProjectMember(project_id=project_id, user_id=member.id))
    try:
        db.flush()
        record_activity(
            db,
            project_id=project_id,
            task_id=None,
            actor=user,
            action="member_added",
            summary=f"added {member.name} to {project.name}",
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="This user is already a project member.") from None
    return member


def remove_member(project_id: int, user_id: int, actor: User, db: Session) -> None:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(actor, "manage_members", project, db)
    if user_id == project.owner_id:
        raise HTTPException(status_code=400, detail="The project owner cannot be removed.")
    membership = db.get(ProjectMember, (project_id, user_id))
    if membership is None:
        raise HTTPException(status_code=404, detail="Project membership not found.")
    db.execute(
        update(Task)
        .where(Task.project_id == project_id, Task.assignee_id == user_id)
        .values(assignee_id=None)
    )
    removed_name = membership.user.name
    db.delete(membership)
    db.flush()
    record_activity(
        db,
        project_id=project_id,
        task_id=None,
        actor=actor,
        action="member_removed",
        summary=f"removed {removed_name} from {project.name}",
    )
    db.commit()


def get_project_metrics(project_id: int, user: User, db: Session) -> ProjectMetrics:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "view_project", project, db)
    counts = {
        status_name: count
        for status_name, count in db.execute(
            select(Task.status, func.count(Task.id))
            .where(Task.project_id == project_id)
            .group_by(Task.status)
        )
    }
    total = sum(counts.values())
    completed = counts.get("Completed", 0)
    return ProjectMetrics(
        total_tasks=total,
        todo_tasks=counts.get("Todo", 0),
        in_progress_tasks=counts.get("In Progress", 0),
        completed_tasks=completed,
        completion_percent=round(completed / total * 100) if total else 0,
    )
