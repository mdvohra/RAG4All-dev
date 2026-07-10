"""meta channel connections

Revision ID: 005
Revises: 004
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

meta_channel_type = postgresql.ENUM(
    "instagram", "messenger", "whatsapp", name="metachanneltype", create_type=False
)
meta_channel_status = postgresql.ENUM(
    "pending", "connected", "error", "disconnected", name="metachannelstatus", create_type=False
)


def upgrade() -> None:
    meta_channel_type.create(op.get_bind(), checkfirst=True)
    meta_channel_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "meta_channel_connections",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False),
        sa.Column("channel", meta_channel_type, nullable=False),
        sa.Column("status", meta_channel_status, nullable=False, server_default="pending"),
        sa.Column("page_id", sa.String(64), nullable=True),
        sa.Column("ig_account_id", sa.String(64), nullable=True),
        sa.Column("phone_number_id", sa.String(64), nullable=True),
        sa.Column("waba_id", sa.String(64), nullable=True),
        sa.Column("access_token_enc", sa.Text(), nullable=False, server_default=""),
        sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("webhook_subscribed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("display_name", sa.String(255), nullable=True),
        sa.Column("last_event_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("tenant_id", "channel", name="uq_meta_channel_tenant_channel"),
    )
    op.create_index("ix_meta_channel_page_id", "meta_channel_connections", ["page_id"])
    op.create_index("ix_meta_channel_ig_account_id", "meta_channel_connections", ["ig_account_id"])
    op.create_index("ix_meta_channel_phone_number_id", "meta_channel_connections", ["phone_number_id"])
    op.create_index("ix_meta_channel_waba_id", "meta_channel_connections", ["waba_id"])
    op.create_index("ix_meta_channel_tenant_id", "meta_channel_connections", ["tenant_id"])


def downgrade() -> None:
    op.drop_index("ix_meta_channel_tenant_id", table_name="meta_channel_connections")
    op.drop_index("ix_meta_channel_waba_id", table_name="meta_channel_connections")
    op.drop_index("ix_meta_channel_phone_number_id", table_name="meta_channel_connections")
    op.drop_index("ix_meta_channel_ig_account_id", table_name="meta_channel_connections")
    op.drop_index("ix_meta_channel_page_id", table_name="meta_channel_connections")
    op.drop_table("meta_channel_connections")
    meta_channel_status.drop(op.get_bind(), checkfirst=True)
    meta_channel_type.drop(op.get_bind(), checkfirst=True)
