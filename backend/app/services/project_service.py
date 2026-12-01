from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.authorization import authorize, visible_project_ids
from app.models import Project, ProjectMember, Task, User
from app.schemas.schemas import MemberCreate, ProjectCreate, ProjectUpdate


def create_project(payload: ProjectCreate, user: User, db: Session) -> Project:
    project = Project(
        name=payload.name,
        description=payload.description.strip(),
        owner_id=user.id,
    )
    project.memberships.append(ProjectMember(user_id=user.id))
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


def list_projects(user: User, db: Session) -> list[Project]:
    return list(
        db.scalars(
            select(Project)
            .where(Project.id.in_(visible_project_ids(user)))
            .options(joinedload(Project.owner), selectinload(Project.members))
            .order_by(Project.updated_at.desc())
        ).unique()
    )


def get_project(project_id: int, user: User, db: Session) -> Project:
    project = db.scalar(
        select(Project)
        .where(Project.id == project_id)
        .options(joinedload(Project.owner), selectinload(Project.members))
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "view_project", project, db)
    return project


def update_project(project_id: int, payload: ProjectUpdate, user: User, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "update_project", project, db)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(project, field, value.strip() if isinstance(value, str) else value)
    db.commit()
    return db.scalar(
        select(Project)
        .where(Project.id == project_id)
        .options(joinedload(Project.owner), selectinload(Project.members))
    )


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
    db.delete(membership)
    db.commit()
