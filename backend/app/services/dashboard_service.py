from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core.authorization import visible_project_ids
from app.models import Notification, Project, ProjectActivity, Task, User
from app.schemas.schemas import DashboardResponse


def get_dashboard(user: User, db: Session) -> DashboardResponse:
    project_ids = visible_project_ids(user)
    project_count, active_count, task_total, completed_count = db.execute(
        select(
            func.count(func.distinct(Project.id)),
            func.count(func.distinct(case((Project.status == "Active", Project.id)))),
            func.count(Task.id),
            func.coalesce(func.sum(case((Task.status == "Completed", 1), else_=0)), 0),
        )
        .select_from(Project)
        .outerjoin(Task, Task.project_id == Project.id)
        .where(Project.id.in_(project_ids))
    ).one()
    recent_projects = list(
        db.scalars(
            select(Project)
            .where(Project.id.in_(project_ids))
            .options(joinedload(Project.owner), selectinload(Project.members))
            .order_by(Project.updated_at.desc())
            .limit(5)
        ).unique()
    )
    project_task_counts = {}
    if recent_projects:
        rows = db.execute(
            select(Task.project_id, Task.status, func.count(Task.id))
            .where(Task.project_id.in_([project.id for project in recent_projects]))
            .group_by(Task.project_id, Task.status)
        )
        for project_id, task_status, count in rows:
            project_task_counts.setdefault(project_id, {})[task_status] = count
    for project in recent_projects:
        counts = project_task_counts.get(project.id, {})
        project.task_count = sum(counts.values())
        project.completed_task_count = counts.get("Completed", 0)
        project.completion_percent = (
            round(project.completed_task_count / project.task_count * 100)
            if project.task_count
            else 0
        )
    recent_tasks = list(
        db.scalars(
            select(Task)
            .where(Task.project_id.in_(project_ids))
            .options(
                joinedload(Task.creator),
                joinedload(Task.assignee),
                joinedload(Task.project),
                joinedload(Task.parent_task),
            )
            .order_by(Task.updated_at.desc())
            .limit(5)
        ).unique()
    )
    recent_activity = list(
        db.scalars(
            select(ProjectActivity)
            .where(ProjectActivity.project_id.in_(project_ids))
            .options(joinedload(ProjectActivity.actor))
            .order_by(ProjectActivity.created_at.desc(), ProjectActivity.id.desc())
            .limit(8)
        )
    )
    unread_notifications = db.scalar(
        select(func.count(Notification.id))
        .join(ProjectActivity, Notification.activity_id == ProjectActivity.id)
        .where(
            Notification.user_id == user.id,
            Notification.read_at.is_(None),
            ProjectActivity.project_id.in_(project_ids),
        )
    ) or 0
    return DashboardResponse(
        total_projects=project_count,
        active_projects=active_count,
        total_tasks=task_total,
        completed_tasks=completed_count,
        pending_tasks=task_total - completed_count,
        recent_projects=recent_projects,
        recent_tasks=recent_tasks,
        recent_activity=recent_activity,
        unread_notifications=unread_notifications,
    )
