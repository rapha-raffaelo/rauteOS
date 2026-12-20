"""Remember each mandate's Google Drive folder by id.

The folder sits under "5. Mandaten" and is made when the mandate is created.
Found by name it would break on the first rename; kept by id it does not.
"""
from alembic import op
import sqlalchemy as sa

revision = '0086_client_drive_folder'
down_revision = '0085_independent_asset_drafts'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('clients', sa.Column('drive_folder_id', sa.String(128), nullable=False, server_default=''))


def downgrade():
    op.drop_column('clients', 'drive_folder_id')
