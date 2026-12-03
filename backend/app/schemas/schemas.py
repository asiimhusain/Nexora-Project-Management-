from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UserCreate(InputModel):
    name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be blank.")
        return normalized


class UserRead(BaseModel):
    id: int
    name: str
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(InputModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: datetime
    user: UserRead


class ProjectCreate(InputModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=3000)
    board_mode: Literal["kanban", "scrum"] = "kanban"

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        normalized = value.strip()
        if len(normalized) < 2:
            raise ValueError("Project name must contain at least 2 characters.")
        return normalized


class ProjectUpdate(InputModel):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=3000)
    status: Literal["Active", "Archived"] | None = None
    board_mode: Literal["kanban", "scrum"] | None = None
    workflow_transitions: list[
        tuple[Literal["Todo", "In Progress", "Completed"], Literal["Todo", "In Progress", "Completed"]]
    ] | None = Field(default=None, min_length=1, max_length=6)

    @field_validator("name", "description", "status", "board_mode", "workflow_transitions")
    @classmethod
    def reject_null_updates(cls, value):
        if value is None:
            raise ValueError("This field cannot be null.")
        return value

    @field_validator("workflow_transitions")
    @classmethod
    def validate_workflow_transitions(cls, values):
        if values is None:
            return None
        if any(source == target for source, target in values):
            raise ValueError("A workflow transition must change status.")
        if len(set(values)) != len(values):
            raise ValueError("Workflow transitions must be unique.")
        return [tuple(transition) for transition in values]


class ProjectRead(BaseModel):
    id: int
    key: str
    name: str
    description: str
    status: str
    board_mode: str
    workflow_transitions: list[list[str]]
    owner_id: int
    owner: UserRead
    members: list[UserRead]
    created_at: datetime
    updated_at: datetime
    task_count: int = 0
    completed_task_count: int = 0
    completion_percent: int = 0

    model_config = ConfigDict(from_attributes=True)


class MemberCreate(InputModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class TaskCreate(InputModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=10000)
    project_id: int
    assignee_id: int | None = None
    issue_type: Literal["Task", "Bug", "Story", "Epic", "Sub-task"] = "Task"
    priority: Literal["Low", "Medium", "High"] = "Medium"
    due_date: date | None = None
    story_points: int | None = Field(default=None, ge=0, le=100)
    component_id: int | None = None
    sprint_id: int | None = None
    parent_task_id: int | None = None
    labels: list[str] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def validate_subtask_parent(self):
        if (self.issue_type == "Sub-task") != (self.parent_task_id is not None):
            raise ValueError("Sub-tasks require a parent issue; other issue types cannot have one.")
        return self

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Task title cannot be blank.")
        return normalized

    @field_validator("labels")
    @classmethod
    def normalize_labels(cls, values: list[str]) -> list[str]:
        labels = []
        for value in values:
            label = value.strip()
            if not label or len(label) > 32:
                raise ValueError("Labels must contain 1 to 32 characters.")
            if label.casefold() not in {item.casefold() for item in labels}:
                labels.append(label)
        return labels


class TaskUpdate(InputModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=10000)
    assignee_id: int | None = None
    issue_type: Literal["Task", "Bug", "Story", "Epic", "Sub-task"] | None = None
    priority: Literal["Low", "Medium", "High"] | None = None
    status: Literal["Todo", "In Progress", "Completed"] | None = None
    due_date: date | None = None
    story_points: int | None = Field(default=None, ge=0, le=100)
    component_id: int | None = None
    sprint_id: int | None = None
    parent_task_id: int | None = None
    labels: list[str] | None = Field(default=None, max_length=10)

    @field_validator("title", "description", "issue_type", "priority", "status", "labels")
    @classmethod
    def reject_null_updates(cls, value):
        if value is None:
            raise ValueError("This field cannot be null.")
        return value

    @field_validator("title")
    @classmethod
    def normalize_title(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("Task title cannot be blank.")
        return value.strip() if value is not None else None

    @field_validator("labels")
    @classmethod
    def normalize_labels(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        labels = []
        for value in values:
            label = value.strip()
            if not label or len(label) > 32:
                raise ValueError("Labels must contain 1 to 32 characters.")
            if label.casefold() not in {item.casefold() for item in labels}:
                labels.append(label)
        return labels


class TaskRead(BaseModel):
    id: int
    issue_key: str
    issue_type: str
    title: str
    description: str
    status: str
    priority: str
    due_date: date | None
    story_points: int | None
    labels: list[str]
    project_id: int
    project_name: str
    creator_id: int
    reporter_id: int
    assignee_id: int | None
    component_id: int | None
    component_name: str | None
    sprint_id: int | None
    sprint_name: str | None
    parent_task_id: int | None
    parent_issue_key: str | None
    creator: UserRead
    reporter: UserRead
    assignee: UserRead | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class TaskPage(BaseModel):
    items: list[TaskRead]
    total: int
    page: int
    page_size: int
    pages: int
    status_counts: dict[str, int] = Field(default_factory=dict)


class TaskCommentCreate(InputModel):
    body: str = Field(min_length=1, max_length=5000)

    @field_validator("body")
    @classmethod
    def normalize_body(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Comment cannot be blank.")
        return normalized


class TaskCommentRead(BaseModel):
    id: int
    task_id: int
    author_id: int
    body: str
    created_at: datetime
    author: UserRead

    model_config = ConfigDict(from_attributes=True)


class ChecklistCreate(InputModel):
    text: str = Field(min_length=1, max_length=300)

    @field_validator("text")
    @classmethod
    def normalize_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Checklist item cannot be blank.")
        return normalized


class ChecklistUpdate(InputModel):
    text: str | None = Field(default=None, min_length=1, max_length=300)
    is_completed: bool | None = None

    @field_validator("text")
    @classmethod
    def normalize_text(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Checklist text cannot be null.")
        normalized = value.strip()
        if not normalized:
            raise ValueError("Checklist item cannot be blank.")
        return normalized

    @field_validator("is_completed")
    @classmethod
    def reject_null_completion(cls, value: bool | None) -> bool:
        if value is None:
            raise ValueError("Completion state cannot be null.")
        return value


class ChecklistRead(BaseModel):
    id: int
    task_id: int
    text: str
    is_completed: bool
    position: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AttachmentRead(BaseModel):
    id: int
    task_id: int
    uploader_id: int
    filename: str
    content_type: str
    size: int
    created_at: datetime
    uploader: UserRead

    model_config = ConfigDict(from_attributes=True)


class ActivityRead(BaseModel):
    id: int
    project_id: int
    task_id: int | None
    actor_id: int | None
    action: str
    summary: str
    created_at: datetime
    actor: UserRead | None

    model_config = ConfigDict(from_attributes=True)


class NotificationRead(BaseModel):
    id: int
    read_at: datetime | None
    created_at: datetime
    activity: ActivityRead

    model_config = ConfigDict(from_attributes=True)


class NotificationPage(BaseModel):
    items: list[NotificationRead]
    unread_count: int


class ProjectComponentCreate(InputModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=500)

    @field_validator("name")
    @classmethod
    def normalize_component_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Component name cannot be blank.")
        return normalized


class ProjectComponentRead(BaseModel):
    id: int
    project_id: int
    name: str
    description: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SprintCreate(InputModel):
    name: str = Field(min_length=1, max_length=120)
    goal: str = Field(default="", max_length=1000)
    start_date: date | None = None
    end_date: date | None = None

    @field_validator("name")
    @classmethod
    def normalize_sprint_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Sprint name cannot be blank.")
        return normalized

    @field_validator("end_date")
    @classmethod
    def validate_end_date(cls, value: date | None, info):
        start_date = info.data.get("start_date")
        if value is not None and start_date is not None and value <= start_date:
            raise ValueError("Sprint end date must be after its start date.")
        return value


class SprintRead(BaseModel):
    id: int
    project_id: int
    name: str
    goal: str
    status: str
    start_date: date | None
    end_date: date | None
    started_at: datetime | None
    completed_at: datetime | None
    initial_issue_count: int
    initial_remaining_points: int
    issue_count: int = 0
    completed_issue_count: int = 0

    model_config = ConfigDict(from_attributes=True)


class SprintBurndownPoint(BaseModel):
    date: date
    ideal_remaining_points: float
    actual_remaining_points: int


class SprintBurndownRead(BaseModel):
    sprint_id: int
    initial_remaining_points: int
    points: list[SprintBurndownPoint]


class TaskLinkCreate(InputModel):
    target_task_id: int | None = None
    target_issue_key: str | None = Field(default=None, min_length=1, max_length=32)
    link_type: Literal["blocks", "relates to", "duplicates"] = "relates to"

    @field_validator("target_issue_key")
    @classmethod
    def normalize_target_key(cls, value: str | None) -> str | None:
        return value.strip().upper() if value is not None else None

    @model_validator(mode="after")
    def validate_target(self):
        if (self.target_task_id is None) == (self.target_issue_key is None):
            raise ValueError("Provide exactly one target issue ID or issue key.")
        return self


class TaskLinkRead(BaseModel):
    id: int
    source_task_id: int
    target_task_id: int
    link_type: str
    created_by_id: int
    created_at: datetime
    source_issue_key: str
    target_issue_key: str
    source_title: str
    target_title: str

    model_config = ConfigDict(from_attributes=True)


class SavedFilterCreate(InputModel):
    name: str = Field(min_length=1, max_length=100)
    jql: str = Field(min_length=1, max_length=1000)

    @field_validator("name", "jql")
    @classmethod
    def normalize_filter_text(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Filter name and query cannot be blank.")
        return normalized


class SavedFilterRead(BaseModel):
    id: int
    name: str
    jql: str
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ProjectMetrics(BaseModel):
    total_tasks: int
    todo_tasks: int
    in_progress_tasks: int
    completed_tasks: int
    completion_percent: int


class DashboardResponse(BaseModel):
    total_projects: int
    active_projects: int
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    recent_projects: list[ProjectRead]
    recent_tasks: list[TaskRead]
    recent_activity: list[ActivityRead] = Field(default_factory=list)
    unread_notifications: int = 0
