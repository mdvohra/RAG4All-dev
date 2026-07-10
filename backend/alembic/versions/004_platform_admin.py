"""platform admin, tenant status, audit logs

Revision ID: 004
Revises: 003
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

tenant_status_enum = postgresql.ENUM("active", "suspended", name="tenantstatus", create_type=False)


def upgrade() -> None:
    tenant_status_enum.create(op.get_bind(), checkfirst=True)

    op.add_column(
        "users",
        sa.Column("is_platform_admin", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "tenants",
        sa.Column("is_system", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column(
        "tenants",
        sa.Column("status", tenant_status_enum, nullable=False, server_default="active"),
    )

    op.create_index("ix_messages_created_at", "messages", ["created_at"], unique=False)
    op.create_index("ix_conversations_tenant_id", "conversations", ["tenant_id"], unique=False)
    op.create_index("ix_users_tenant_id", "users", ["tenant_id"], unique=False)

    op.create_table(
        "platform_audit_logs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("admin_user_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target_tenant_id", sa.UUID(), nullable=True),
        sa.Column("target_resource", sa.String(length=255), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=True),
        sa.ForeignKeyConstraint(["admin_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_tenant_id"], ["tenants.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_platform_audit_logs_created_at", "platform_audit_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_platform_audit_logs_created_at", table_name="platform_audit_logs")
    op.drop_table("platform_audit_logs")
    op.drop_index("ix_users_tenant_id", table_name="users")
    op.drop_index("ix_conversations_tenant_id", table_name="conversations")
    op.drop_index("ix_messages_created_at", table_name="messages")
    op.drop_column("tenants", "status")
    op.drop_column("tenants", "is_system")
    op.drop_column("users", "is_platform_admin")
    tenant_status_enum.drop(op.get_bind(), checkfirst=True)
