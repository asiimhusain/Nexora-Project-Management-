"""Add project keys, issue metadata, sprints, links, and saved filters."""

from alembic import op
import sqlalchemy as sa

revision = "0003_jira_agile"
down_revision = "0002_collaboration_workflows"
branch_labels = None
depends_on = None


DEFAULT_WORKFLOW = (
    '[["Todo","In Progress"],["Todo","Completed"],'
    '["In Progress","Todo"],["In Progress","Completed"],'
    '["Completed","Todo"],["Completed","In Progress"]]'
)


def upgrade() -> None:
    op.add_column(
        "projects",
        sa.Column("key", sa.String(length=12), nullable=True),
    )
    op.add_column(
        "projects",
        sa.Column(
            "board_mode",
            sa.String(length=12),
            nullable=False,
            server_default="kanban",
        ),
    )
    op.add_column(
        "projects",
        sa.Column(
            "workflow_transitions",
            sa.JSON(),
            nullable=False,
            server_default=sa.text(f"'{DEFAULT_WORKFLOW}'"),
        ),
    )
    op.execute(
        "UPDATE projects SET key = upper(substr(replace(name, ' ', ''), 1, "
        "11 - length(CAST(id AS TEXT)))) "
        "|| '-' || id WHERE key IS NULL"
    )
    op.create_index("uq_projects_key", "projects", ["key"], unique=True)
    with op.batch_alter_table("projects") as batch_op:
        batch_op.create_check_constraint(
            "ck_projects_board_mode", "board_mode IN ('kanban', 'scrum')"
        )

    op.create_table(
        "project_components",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("project_id", "name", name="uq_project_components_name"),
    )
    op.create_index(
        "ix_project_components_project_id", "project_components", ["project_id"]
    )

    op.create_table(
        "sprints",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("project_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("goal", sa.String(length=1000), nullable=False, server_default=""),
        sa.Column("status", sa.String(length=12), nullable=False, server_default="Planned"),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("initial_issue_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "initial_remaining_points", sa.Integer(), nullable=False, server_default="0"
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('Planned', 'Active', 'Completed')", name="ck_sprints_status"
        ),
        sa.CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date > start_date",
            name="ck_sprints_date_range",
        ),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_sprints_project_status", "sprints", ["project_id", "status"])

    op.add_column(
        "tasks",
        sa.Column("issue_key", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "tasks",
        sa.Column(
            "issue_type",
            sa.String(length=16),
            nullable=False,
            server_default="Task",
        ),
    )
    op.add_column(
        "tasks",
        sa.Column("story_points", sa.Integer(), nullable=True),
    )
    op.add_column(
        "tasks",
        sa.Column("component_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "tasks",
        sa.Column("sprint_id", sa.Integer(), nullable=True),
    )
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.create_foreign_key(
            "fk_tasks_component_id_project_components",
            "project_components",
            ["component_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_foreign_key(
            "fk_tasks_sprint_id_sprints",
            "sprints",
            ["sprint_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch_op.create_check_constraint(
            "ck_tasks_issue_type", "issue_type IN ('Task', 'Bug', 'Story', 'Epic')"
        )
        batch_op.create_check_constraint(
            "ck_tasks_story_points",
            "story_points IS NULL OR story_points BETWEEN 0 AND 100",
        )
    op.create_index("uq_tasks_issue_key", "tasks", ["issue_key"], unique=True)
    op.create_index("ix_tasks_component_id", "tasks", ["component_id"])
    op.create_index("ix_tasks_sprint_id", "tasks", ["sprint_id"])
    op.execute(
        "UPDATE tasks SET issue_key = (SELECT projects.key FROM projects "
        "WHERE projects.id = tasks.project_id) || '-' || tasks.id "
        "WHERE issue_key IS NULL"
    )

    op.create_table(
        "sprint_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("sprint_id", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.Integer(), nullable=True),
        sa.Column("points_delta", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["sprint_id"], ["sprints.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["task_id"], ["tasks.id"], ondelete="SET NULL"),
    )
    op.create_index(
        "ix_sprint_events_sprint_created", "sprint_events", ["sprint_id", "created_at"]
    )

    op.create_table(
        "task_links",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_task_id", sa.Integer(), nullable=False),
        sa.Column("target_task_id", sa.Integer(), nullable=False),
        sa.Column("link_type", sa.String(length=16), nullable=False),
        sa.Column("created_by_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "link_type IN ('blocks', 'relates to', 'duplicates')",
            name="ck_task_links_type",
        ),
        sa.CheckConstraint(
            "source_task_id != target_task_id", name="ck_task_links_not_self"
        ),
        sa.ForeignKeyConstraint(["source_task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_task_id"], ["tasks.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint(
            "source_task_id", "target_task_id", "link_type", name="uq_task_links_pair"
        ),
    )
    op.create_index("ix_task_links_source_task_id", "task_links", ["source_task_id"])
    op.create_index("ix_task_links_target_task_id", "task_links", ["target_task_id"])

    op.create_table(
        "saved_filters",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("jql", sa.String(length=1000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "name", name="uq_saved_filters_user_name"),
    )
    op.create_index(
        "ix_saved_filters_user_updated", "saved_filters", ["user_id", "updated_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_saved_filters_user_updated", table_name="saved_filters")
    op.drop_table("saved_filters")
    op.drop_index("ix_task_links_target_task_id", table_name="task_links")
    op.drop_index("ix_task_links_source_task_id", table_name="task_links")
    op.drop_table("task_links")
    op.drop_index("ix_sprint_events_sprint_created", table_name="sprint_events")
    op.drop_table("sprint_events")
    op.drop_index("ix_tasks_sprint_id", table_name="tasks")
    op.drop_index("ix_tasks_component_id", table_name="tasks")
    op.drop_index("uq_tasks_issue_key", table_name="tasks")
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_constraint("ck_tasks_story_points", type_="check")
        batch_op.drop_constraint("ck_tasks_issue_type", type_="check")
        batch_op.drop_constraint("fk_tasks_sprint_id_sprints", type_="foreignkey")
        batch_op.drop_constraint("fk_tasks_component_id_project_components", type_="foreignkey")
    op.drop_column("tasks", "sprint_id")
    op.drop_column("tasks", "component_id")
    op.drop_column("tasks", "story_points")
    op.drop_column("tasks", "issue_type")
    op.drop_column("tasks", "issue_key")
    op.drop_index("ix_sprints_project_status", table_name="sprints")
    op.drop_table("sprints")
    op.drop_index("ix_project_components_project_id", table_name="project_components")
    op.drop_table("project_components")
    with op.batch_alter_table("projects") as batch_op:
        batch_op.drop_constraint("ck_projects_board_mode", type_="check")
    op.drop_index("uq_projects_key", table_name="projects")
    op.drop_column("projects", "workflow_transitions")
    op.drop_column("projects", "board_mode")
    op.drop_column("projects", "key")
