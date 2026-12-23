"""Opt-in Web Push devices and durable High Alert deliveries."""
from alembic import op
import sqlalchemy as sa

revision = '0089_web_push'
down_revision = '0088_asset_briefing_lock'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('push_devices',
        sa.Column('id', sa.String(64), primary_key=True),
        sa.Column('owner', sa.String(320), nullable=False),
        sa.Column('subscription', sa.JSON(), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('last_test_at', sa.DateTime(timezone=True)),
        sa.Column('last_sent_at', sa.DateTime(timezone=True)),
        sa.Column('last_error', sa.String(160), nullable=False))
    op.create_index('ix_push_devices_owner','push_devices',['owner'])
    op.create_table('push_deliveries',
        sa.Column('id', sa.String(64), primary_key=True),
        sa.Column('device_id', sa.String(64), sa.ForeignKey('push_devices.id',ondelete='CASCADE'), nullable=False),
        sa.Column('analysis_id', sa.Integer(), sa.ForeignKey('analyses.id',ondelete='CASCADE'), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('next_attempt_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('lease_until', sa.DateTime(timezone=True)),
        sa.Column('sent_at', sa.DateTime(timezone=True)),
        sa.Column('error', sa.String(160), nullable=False))
    op.create_index('ix_push_deliveries_device_id','push_deliveries',['device_id'])
    op.create_index('ix_push_deliveries_status','push_deliveries',['status'])


def downgrade():
    op.drop_table('push_deliveries')
    op.drop_table('push_devices')
