from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.authorization import visible_project_ids
from app.models import Project, Task, User
from app.schemas.schemas import DashboardResponse


def get_dashboard(user: User, db: Session) -> DashboardResponse:
    project_ids = visible_project_ids(user)
    project_count = db.scalar(
        select(func.count(Project.id)).where(Project.id.in_(project_ids))
    ) or 0
    active_count = db.scalar(
        select(func.count(Project.id)).where(
            Project.id.in_(project_ids), Project.status == "Active"
        )
    ) or 0
    task_total = db.scalar(
        select(func.count(Task.id)).where(Task.project_id.in_(project_ids))
    ) or 0
    completed_count = db.scalar(
        select(func.count(Task.id)).where(
            Task.project_id.in_(project_ids), Task.status == "Completed"
        )
    ) or 0
    recent_projects = list(
        db.scalars(
            select(Project)
            .where(Project.id.in_(project_ids))
            .options(joinedload(Project.owner), selectinload(Project.members))
            .order_by(Project.updated_at.desc())
            .limit(5)
        ).unique()
    )
    recent_tasks = list(
        db.scalars(
            select(Task)
            .where(Task.project_id.in_(project_ids))
            .options(joinedload(Task.creator), joinedload(Task.assignee))
            .order_by(Task.updated_at.desc())
            .limit(5)
        ).unique()
    )
    return DashboardResponse(
        total_projects=project_count,
        active_projects=active_count,
        total_tasks=task_total,
        completed_tasks=completed_count,
        pending_tasks=task_total - completed_count,
        recent_projects=recent_projects,
        recent_tasks=recent_tasks,
    )
