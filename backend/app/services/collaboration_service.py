import re
from pathlib import PureWindowsPath
from urllib.parse import quote

from fastapi import HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.authorization import authorize, visible_project_ids
from app.models import (
    Notification,
    Project,
    ProjectActivity,
    ProjectMember,
    Task,
    TaskAttachment,
    TaskChecklistItem,
    TaskComment,
    User,
)
from app.models.entities import utc_now
from app.schemas.schemas import ChecklistCreate, ChecklistUpdate, TaskCommentCreate

MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
CONTENT_TYPE_PATTERN = re.compile(r"[A-Za-z0-9!#$&^_.+-]+/[A-Za-z0-9!#$&^_.+-]+")


def _get_task(task_id: int, user: User, db: Session, action: str) -> Task:
    task = db.get(Task, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    authorize(user, action, task, db)
    return task


def record_activity(
    db: Session,
    *,
    project_id: int,
    task_id: int | None,
    actor: User,
    action: str,
    summary: str,
) -> ProjectActivity:
    project = db.get(Project, project_id)
    if project is not None:
        project.updated_at = utc_now()
    activity = ProjectActivity(
        project_id=project_id,
        task_id=task_id,
        actor_id=actor.id,
        action=action,
        summary=summary,
    )
    db.add(activity)
    db.flush()
    members = db.scalars(
        select(ProjectMember.user_id).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id != actor.id,
        )
    )
    db.add_all(
        Notification(user_id=member_id, activity_id=activity.id) for member_id in members
    )
    return activity


def list_project_activity(
    project_id: int, limit: int, user: User, db: Session
) -> list[ProjectActivity]:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    authorize(user, "view_activity", project, db)
    return list(
        db.scalars(
            select(ProjectActivity)
            .where(ProjectActivity.project_id == project_id)
            .options(joinedload(ProjectActivity.actor))
            .order_by(ProjectActivity.created_at.desc(), ProjectActivity.id.desc())
            .limit(limit)
        )
    )


def list_comments(task_id: int, user: User, db: Session) -> list[TaskComment]:
    _get_task(task_id, user, db, "view_task")
    return list(
        db.scalars(
            select(TaskComment)
            .where(TaskComment.task_id == task_id)
            .options(joinedload(TaskComment.author))
            .order_by(TaskComment.created_at, TaskComment.id)
        )
    )


def add_comment(
    task_id: int, payload: TaskCommentCreate, user: User, db: Session
) -> TaskComment:
    task = _get_task(task_id, user, db, "add_comment")
    comment = TaskComment(task_id=task.id, author_id=user.id, body=payload.body)
    db.add(comment)
    db.flush()
    record_activity(
        db,
        project_id=task.project_id,
        task_id=task.id,
        actor=user,
        action="commented",
        summary=f"commented on {task.title}",
    )
    db.commit()
    return db.scalar(
        select(TaskComment)
        .where(TaskComment.id == comment.id)
        .options(joinedload(TaskComment.author))
    )


def list_checklist(task_id: int, user: User, db: Session) -> list[TaskChecklistItem]:
    _get_task(task_id, user, db, "view_task")
    return list(
        db.scalars(
            select(TaskChecklistItem)
            .where(TaskChecklistItem.task_id == task_id)
            .order_by(TaskChecklistItem.position, TaskChecklistItem.id)
        )
    )


def add_checklist_item(
    task_id: int, payload: ChecklistCreate, user: User, db: Session
) -> TaskChecklistItem:
    task = _get_task(task_id, user, db, "manage_checklist")
    position = (
        db.scalar(
            select(func.max(TaskChecklistItem.position)).where(
                TaskChecklistItem.task_id == task.id
            )
        )
        or 0
    ) + 1
    item = TaskChecklistItem(task_id=task.id, text=payload.text, position=position)
    db.add(item)
    db.flush()
    record_activity(
        db,
        project_id=task.project_id,
        task_id=task.id,
        actor=user,
        action="checklist",
        summary=f"added a checklist item to {task.title}",
    )
    db.commit()
    db.refresh(item)
    return item


def update_checklist_item(
    task_id: int,
    item_id: int,
    payload: ChecklistUpdate,
    user: User,
    db: Session,
) -> TaskChecklistItem:
    task = _get_task(task_id, user, db, "manage_checklist")
    item = db.get(TaskChecklistItem, item_id)
    if item is None or item.task_id != task.id:
        raise HTTPException(status_code=404, detail="Checklist item not found.")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="Provide at least one checklist change.")
    for field, value in changes.items():
        setattr(item, field, value)
    db.flush()
    record_activity(
        db,
        project_id=task.project_id,
        task_id=task.id,
        actor=user,
        action="checklist",
        summary=f"updated a checklist item on {task.title}",
    )
    db.commit()
    db.refresh(item)
    return item


def delete_checklist_item(task_id: int, item_id: int, user: User, db: Session) -> None:
    task = _get_task(task_id, user, db, "manage_checklist")
    item = db.get(TaskChecklistItem, item_id)
    if item is None or item.task_id != task.id:
        raise HTTPException(status_code=404, detail="Checklist item not found.")
    db.delete(item)
    record_activity(
        db,
        project_id=task.project_id,
        task_id=task.id,
        actor=user,
        action="checklist",
        summary=f"removed a checklist item from {task.title}",
    )
    db.commit()


def list_attachments(task_id: int, user: User, db: Session) -> list[TaskAttachment]:
    _get_task(task_id, user, db, "view_task")
    return list(
        db.scalars(
            select(TaskAttachment)
            .where(TaskAttachment.task_id == task_id)
            .options(joinedload(TaskAttachment.uploader))
            .order_by(TaskAttachment.created_at.desc(), TaskAttachment.id.desc())
        )
    )


async def add_attachment(
    task_id: int, upload: UploadFile, user: User, db: Session
) -> TaskAttachment:
    task = _get_task(task_id, user, db, "manage_attachments")
    filename = PureWindowsPath(upload.filename or "attachment").name
    filename = "".join(
        character for character in filename if character.isprintable()
    ).strip()
    if not filename or len(filename) > 255:
        raise HTTPException(status_code=400, detail="Attachment filename is invalid.")

    content = await upload.read(MAX_ATTACHMENT_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Attachment cannot be empty.")
    if len(content) > MAX_ATTACHMENT_BYTES:
        raise HTTPException(status_code=413, detail="Attachment must be 10 MB or smaller.")

    content_type = upload.content_type or "application/octet-stream"
    if len(content_type) > 120 or not CONTENT_TYPE_PATTERN.fullmatch(content_type):
        content_type = "application/octet-stream"

    attachment = TaskAttachment(
        task_id=task.id,
        uploader_id=user.id,
        filename=filename,
        content_type=content_type,
        size=len(content),
        content=content,
    )
    db.add(attachment)
    db.flush()
    record_activity(
        db,
        project_id=task.project_id,
        task_id=task.id,
        actor=user,
        action="attachment",
        summary=f"attached {filename} to {task.title}",
    )
    db.commit()
    return db.scalar(
        select(TaskAttachment)
        .where(TaskAttachment.id == attachment.id)
        .options(joinedload(TaskAttachment.uploader))
    )


def _get_attachment(
    task_id: int, attachment_id: int, user: User, db: Session, action: str
) -> tuple[Task, TaskAttachment]:
    task = _get_task(task_id, user, db, "view_task")
    attachment = db.get(TaskAttachment, attachment_id)
    if attachment is None or attachment.task_id != task.id:
        raise HTTPException(status_code=404, detail="Attachment not found.")
    if action != "view":
        authorize(user, action, task, db, proposed={"uploader_id": attachment.uploader_id})
    return task, attachment


def download_attachment(
    task_id: int, attachment_id: int, user: User, db: Session
) -> Response:
    _, attachment = _get_attachment(task_id, attachment_id, user, db, "view")
    disposition_name = quote(attachment.filename, safe="")
    return Response(
        content=attachment.content,
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{disposition_name}",
            "X-Content-Type-Options": "nosniff",
        },
    )


def delete_attachment(
    task_id: int, attachment_id: int, user: User, db: Session
) -> None:
    task, attachment = _get_attachment(
        task_id, attachment_id, user, db, "delete_attachment"
    )
    filename = attachment.filename
    db.delete(attachment)
    record_activity(
        db,
        project_id=task.project_id,
        task_id=task.id,
        actor=user,
        action="attachment",
        summary=f"removed {filename} from {task.title}",
    )
    db.commit()


def list_notifications(
    user: User, unread_only: bool, limit: int, db: Session
) -> dict:
    unread_count = db.scalar(
        select(func.count(Notification.id))
        .join(ProjectActivity, Notification.activity_id == ProjectActivity.id)
        .where(
            Notification.user_id == user.id,
            Notification.read_at.is_(None),
            ProjectActivity.project_id.in_(visible_project_ids(user)),
        )
    ) or 0
    filters = [
        Notification.user_id == user.id,
        Notification.activity_id.in_(
            select(ProjectActivity.id).where(
                ProjectActivity.project_id.in_(visible_project_ids(user))
            )
        ),
    ]
    if unread_only:
        filters.append(Notification.read_at.is_(None))
    notifications = list(
        db.scalars(
            select(Notification)
            .where(*filters)
            .options(
                joinedload(Notification.activity).joinedload(ProjectActivity.actor)
            )
            .order_by(Notification.created_at.desc(), Notification.id.desc())
            .limit(limit)
        )
    )
    for notification in notifications:
        authorize(user, "view_notification", notification, db)
    return {"items": notifications, "unread_count": unread_count}


def mark_notification_read(notification_id: int, user: User, db: Session) -> Notification:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification not found.")
    authorize(user, "update_notification", notification, db)
    if notification.read_at is None:
        notification.read_at = utc_now()
        db.commit()
    return db.scalar(
        select(Notification)
        .where(Notification.id == notification.id)
        .options(joinedload(Notification.activity).joinedload(ProjectActivity.actor))
    )


def mark_all_notifications_read(user: User, db: Session) -> None:
    notifications = list(
        db.scalars(
            select(Notification).where(
                Notification.user_id == user.id,
                Notification.read_at.is_(None),
                Notification.activity_id.in_(
                    select(ProjectActivity.id).where(
                        ProjectActivity.project_id.in_(visible_project_ids(user))
                    )
                ),
            )
        )
    )
    timestamp = utc_now()
    for notification in notifications:
        authorize(user, "update_notification", notification, db)
        notification.read_at = timestamp
    db.commit()
