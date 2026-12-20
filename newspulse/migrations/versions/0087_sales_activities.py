"""Reminders and meeting history on sales cards."""
from alembic import op
import sqlalchemy as sa

revision = "0087_sales_activities"
down_revision = "0086_client_drive_folder"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("tasks") as batch:
        batch.add_column(sa.Column("deal_id", sa.Integer(), nullable=True))
        batch.create_foreign_key("fk_tasks_deal_id", "deals", ["deal_id"], ["id"], ondelete="CASCADE")
        batch.create_index("ix_tasks_deal_id", ["deal_id"])
    op.create_table("deal_meetings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("deal_id", sa.Integer(), sa.ForeignKey("deals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("participants", sa.String(300), nullable=False),
        sa.Column("location", sa.String(300), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.CheckConstraint("status IN ('geplant','erledigt','abgesagt')", name="ck_deal_meetings_status"))
    op.create_index("ix_deal_meetings_deal_id", "deal_meetings", ["deal_id"])


def downgrade():
    op.drop_table("deal_meetings")
    with op.batch_alter_table("tasks") as batch:
        batch.drop_index("ix_tasks_deal_id")
        batch.drop_constraint("fk_tasks_deal_id", type_="foreignkey")
        batch.drop_column("deal_id")
