"""Keep an asset attempt reserved while a person clarifies its briefing."""
from alembic import op
import sqlalchemy as sa

revision = "0088_asset_briefing_lock"
down_revision = "0087_sales_activities"
branch_labels = None
depends_on = None


def _index(condition):
    op.create_index("uq_opportunity_asset_running", "opportunity_asset_runs", ["workspace_id"], unique=True,
                    sqlite_where=sa.text(condition), postgresql_where=sa.text(condition))


def upgrade():
    op.drop_index("uq_opportunity_asset_running", table_name="opportunity_asset_runs")
    _index("status IN ('running','clarification')")


def downgrade():
    op.drop_index("uq_opportunity_asset_running", table_name="opportunity_asset_runs")
    _index("status = 'running'")
