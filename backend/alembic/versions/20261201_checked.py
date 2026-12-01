"""新增视频绩效核对状态。"""
from alembic import op
import sqlalchemy as sa
revision = "20261201_checked"
down_revision = "20261109_05"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("video_snapshots", sa.Column("is_checked", sa.Boolean(), nullable=False, server_default=sa.text("0")))

def downgrade():
    op.drop_column("video_snapshots", "is_checked")
