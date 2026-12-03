"""Support parent-child task relationships."""

from alembic import op
import sqlalchemy as sa

revision = "0004_task_subtasks"
down_revision = "0003_jira_agile"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.add_column(sa.Column("parent_task_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_tasks_parent_task_id_tasks",
            "tasks",
            ["parent_task_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.drop_constraint("ck_tasks_issue_type", type_="check")
        batch_op.create_check_constraint(
            "ck_tasks_issue_type",
            "issue_type IN ('Task', 'Bug', 'Story', 'Epic', 'Sub-task')",
        )
    op.create_index("ix_tasks_parent_task_id", "tasks", ["parent_task_id"])


def downgrade() -> None:
    op.execute(
        "UPDATE tasks SET issue_type = 'Task', parent_task_id = NULL "
        "WHERE issue_type = 'Sub-task'"
    )
    with op.batch_alter_table("tasks") as batch_op:
        batch_op.drop_constraint("ck_tasks_issue_type", type_="check")
        batch_op.create_check_constraint(
            "ck_tasks_issue_type", "issue_type IN ('Task', 'Bug', 'Story', 'Epic')"
        )
        batch_op.drop_constraint("fk_tasks_parent_task_id_tasks", type_="foreignkey")
        batch_op.drop_column("parent_task_id")
    op.drop_index("ix_tasks_parent_task_id", table_name="tasks")
