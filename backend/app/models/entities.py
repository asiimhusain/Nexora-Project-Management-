from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def default_workflow_transitions() -> list[list[str]]:
    statuses = ("Todo", "In Progress", "Completed")
    return [[source, target] for source in statuses for target in statuses if source != target]


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    owned_projects: Mapped[list["Project"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    memberships: Mapped[list["ProjectMember"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class ProjectMember(Base):
    __tablename__ = "project_members"
    __table_args__ = (Index("ix_project_members_user_project", "user_id", "project_id"),)

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped["Project"] = relationship(back_populates="memberships")
    user: Mapped["User"] = relationship(back_populates="memberships")


class Project(TimestampMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("status IN ('Active', 'Archived')", name="ck_projects_status"),
        CheckConstraint("board_mode IN ('kanban', 'scrum')", name="ck_projects_board_mode"),
        Index("uq_projects_key", "key", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str | None] = mapped_column(String(12), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Active")
    board_mode: Mapped[str] = mapped_column(String(12), nullable=False, default="kanban")
    workflow_transitions: Mapped[list[list[str]]] = mapped_column(
        JSON, nullable=False, default=default_workflow_transitions
    )
    owner_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )

    owner: Mapped[User] = relationship(back_populates="owned_projects")
    memberships: Mapped[list[ProjectMember]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    members: Mapped[list[User]] = relationship(
        secondary="project_members", viewonly=True
    )
    tasks: Mapped[list["Task"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    activities: Mapped[list["ProjectActivity"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    components: Mapped[list["ProjectComponent"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    sprints: Mapped[list["Sprint"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ProjectComponent(Base):
    __tablename__ = "project_components"
    __table_args__ = (
        UniqueConstraint("project_id", "name", name="uq_project_components_name"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped[Project] = relationship(back_populates="components")
    tasks: Mapped[list["Task"]] = relationship(back_populates="component")


class Sprint(TimestampMixin, Base):
    __tablename__ = "sprints"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Planned', 'Active', 'Completed')", name="ck_sprints_status"
        ),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date > start_date",
            name="ck_sprints_date_range",
        ),
        Index("ix_sprints_project_status", "project_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    goal: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="Planned")
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    initial_issue_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    initial_remaining_points: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    project: Mapped[Project] = relationship(back_populates="sprints")
    tasks: Mapped[list["Task"]] = relationship(back_populates="sprint")
    events: Mapped[list["SprintEvent"]] = relationship(
        back_populates="sprint", cascade="all, delete-orphan"
    )


class SavedFilter(TimestampMixin, Base):
    __tablename__ = "saved_filters"
    __table_args__ = (
        UniqueConstraint("user_id", "name", name="uq_saved_filters_user_name"),
        Index("ix_saved_filters_user_updated", "user_id", "updated_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    jql: Mapped[str] = mapped_column(String(1000), nullable=False)

    user: Mapped[User] = relationship()


class SprintEvent(Base):
    __tablename__ = "sprint_events"
    __table_args__ = (Index("ix_sprint_events_sprint_created", "sprint_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sprint_id: Mapped[int] = mapped_column(
        ForeignKey("sprints.id", ondelete="CASCADE"), nullable=False
    )
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"))
    points_delta: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    sprint: Mapped[Sprint] = relationship(back_populates="events")
    task: Mapped["Task | None"] = relationship()


class Task(TimestampMixin, Base):
    __tablename__ = "tasks"
    __table_args__ = (
        CheckConstraint(
            "status IN ('Todo', 'In Progress', 'Completed')", name="ck_tasks_status"
        ),
        CheckConstraint("priority IN ('Low', 'Medium', 'High')", name="ck_tasks_priority"),
        CheckConstraint(
            "issue_type IN ('Task', 'Bug', 'Story', 'Epic', 'Sub-task')",
            name="ck_tasks_issue_type",
        ),
        CheckConstraint(
            "story_points IS NULL OR story_points BETWEEN 0 AND 100",
            name="ck_tasks_story_points",
        ),
        Index("ix_tasks_project_status_priority", "project_id", "status", "priority"),
        Index("uq_tasks_issue_key", "issue_key", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    issue_key: Mapped[str | None] = mapped_column(String(32), nullable=True)
    issue_type: Mapped[str] = mapped_column(String(16), nullable=False, default="Task")
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Todo")
    priority: Mapped[str] = mapped_column(String(10), nullable=False, default="Medium")
    due_date: Mapped[date | None] = mapped_column(Date)
    story_points: Mapped[int | None] = mapped_column(Integer)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    creator_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    component_id: Mapped[int | None] = mapped_column(
        ForeignKey("project_components.id", ondelete="SET NULL"), index=True
    )
    sprint_id: Mapped[int | None] = mapped_column(
        ForeignKey("sprints.id", ondelete="SET NULL"), index=True
    )
    parent_task_id: Mapped[int | None] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"), index=True
    )
    labels: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    project: Mapped[Project] = relationship(back_populates="tasks")
    creator: Mapped[User] = relationship(foreign_keys=[creator_id])
    assignee: Mapped[User | None] = relationship(foreign_keys=[assignee_id])
    component: Mapped[ProjectComponent | None] = relationship(back_populates="tasks")
    sprint: Mapped[Sprint | None] = relationship(back_populates="tasks")
    parent_task: Mapped["Task | None"] = relationship(
        back_populates="subtasks",
        remote_side="Task.id",
        foreign_keys=[parent_task_id],
    )
    subtasks: Mapped[list["Task"]] = relationship(
        back_populates="parent_task",
        foreign_keys=[parent_task_id],
    )
    comments: Mapped[list["TaskComment"]] = relationship(
        back_populates="task", cascade="all, delete-orphan", order_by="TaskComment.created_at"
    )
    checklist_items: Mapped[list["TaskChecklistItem"]] = relationship(
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskChecklistItem.position",
    )
    attachments: Mapped[list["TaskAttachment"]] = relationship(
        back_populates="task", cascade="all, delete-orphan"
    )
    outbound_links: Mapped[list["TaskLink"]] = relationship(
        back_populates="source",
        foreign_keys="TaskLink.source_task_id",
        cascade="all, delete-orphan",
    )
    inbound_links: Mapped[list["TaskLink"]] = relationship(
        back_populates="target",
        foreign_keys="TaskLink.target_task_id",
        cascade="all, delete-orphan",
    )

    @property
    def project_name(self) -> str:
        return self.project.name

    @property
    def parent_issue_key(self) -> str | None:
        return self.parent_task.issue_key if self.parent_task else None

    @property
    def parent_issue_key(self) -> str | None:
        return self.parent_task.issue_key if self.parent_task else None

    @property
    def reporter_id(self) -> int:
        return self.creator_id

    @property
    def reporter(self) -> User:
        return self.creator

    @property
    def component_name(self) -> str | None:
        return self.component.name if self.component else None

    @property
    def sprint_name(self) -> str | None:
        return self.sprint.name if self.sprint else None


class TaskLink(Base):
    __tablename__ = "task_links"
    __table_args__ = (
        CheckConstraint(
            "link_type IN ('blocks', 'relates to', 'duplicates')",
            name="ck_task_links_type",
        ),
        CheckConstraint("source_task_id != target_task_id", name="ck_task_links_not_self"),
        UniqueConstraint(
            "source_task_id", "target_task_id", "link_type", name="uq_task_links_pair"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_task_id: Mapped[int] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_task_id: Mapped[int] = mapped_column(
        ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True
    )
    link_type: Mapped[str] = mapped_column(String(16), nullable=False)
    created_by_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    source: Mapped[Task] = relationship(
        back_populates="outbound_links", foreign_keys=[source_task_id]
    )
    target: Mapped[Task] = relationship(
        back_populates="inbound_links", foreign_keys=[target_task_id]
    )
    created_by: Mapped[User] = relationship()

    @property
    def source_issue_key(self) -> str:
        return self.source.issue_key

    @property
    def target_issue_key(self) -> str:
        return self.target.issue_key

    @property
    def source_title(self) -> str:
        return self.source.title

    @property
    def target_title(self) -> str:
        return self.target.title


class TaskComment(Base):
    __tablename__ = "task_comments"
    __table_args__ = (Index("ix_task_comments_task_created", "task_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    task: Mapped[Task] = relationship(back_populates="comments")
    author: Mapped[User] = relationship()


class TaskChecklistItem(TimestampMixin, Base):
    __tablename__ = "task_checklist_items"
    __table_args__ = (Index("ix_checklist_task_position", "task_id", "position"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(String(300), nullable=False)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    task: Mapped[Task] = relationship(back_populates="checklist_items")


class TaskAttachment(Base):
    __tablename__ = "task_attachments"
    __table_args__ = (Index("ix_task_attachments_task_created", "task_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("tasks.id", ondelete="CASCADE"))
    uploader_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    task: Mapped[Task] = relationship(back_populates="attachments")
    uploader: Mapped[User] = relationship()


class ProjectActivity(Base):
    __tablename__ = "project_activities"
    __table_args__ = (Index("ix_activities_project_created", "project_id", "created_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"))
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    project: Mapped[Project] = relationship(back_populates="activities")
    task: Mapped[Task | None] = relationship()
    actor: Mapped[User | None] = relationship()
    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="activity", cascade="all, delete-orphan"
    )


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (
        Index("ix_notifications_user_read_created", "user_id", "read_at", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    activity_id: Mapped[int] = mapped_column(
        ForeignKey("project_activities.id", ondelete="CASCADE")
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    user: Mapped[User] = relationship()
    activity: Mapped[ProjectActivity] = relationship(back_populates="notifications")


class AuthSession(Base):
    __tablename__ = "auth_sessions"
    __table_args__ = (Index("ix_auth_sessions_user_expires", "user_id", "expires_at"),)

    token_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship()
