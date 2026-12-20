"""Mandate folders in Google Drive, and the released texts that live there.

Each mandate's folder under "5. Mandaten" is remembered by id; found by name it
would break on the first rename. A released text put into Drive becomes a
Google Doc the client can comment on and change; ``drive_documents`` keeps its
id and what RauteOS last read back from it.
"""
from alembic import op
import sqlalchemy as sa

revision = '0086_client_drive_folder'
down_revision = '0085_independent_asset_drafts'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('clients', sa.Column('drive_folder_id', sa.String(128), nullable=False, server_default=''))
    op.create_table(
        'drive_documents',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('client_id', sa.Integer(), sa.ForeignKey('clients.id', ondelete='CASCADE'), nullable=False),
        sa.Column('text_type', sa.String(16), nullable=False),
        sa.Column('text_id', sa.Integer(), nullable=False),
        sa.Column('file_id', sa.String(128), nullable=False, unique=True),
        sa.Column('url', sa.String(512), nullable=False, server_default=''),
        sa.Column('uploaded_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('baseline_text', sa.Text(), nullable=False, server_default=''),
        sa.Column('drive_text', sa.Text(), nullable=False, server_default=''),
        sa.Column('drive_modified_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('drive_modified_by', sa.String(200), nullable=False, server_default=''),
        sa.Column('comments', sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
        sa.Column('checked_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('gone', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint('text_type', 'text_id', name='uq_drive_documents_text'),
    )
    op.create_index('ix_drive_documents_client_id', 'drive_documents', ['client_id'])


def downgrade():
    op.drop_index('ix_drive_documents_client_id', table_name='drive_documents')
    op.drop_table('drive_documents')
    op.drop_column('clients', 'drive_folder_id')
