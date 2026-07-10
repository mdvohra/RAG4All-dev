"""data sources and schema cache for text-to-sql

Revision ID: 003
Revises: 002_users
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "003"
down_revision: Union[str, None] = "002_users"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

db_type_enum = postgresql.ENUM("postgres", "mysql", "mssql", "supabase", name="dbtype", create_type=False)
connection_status_enum = postgresql.ENUM(
    "disconnected", "connected", "error", name="connectionstatus", create_type=False
)
relation_type_enum = postgresql.ENUM("fk", "inferred", name="relationtype", create_type=False)


def upgrade() -> None:
    db_type_enum.create(op.get_bind(), checkfirst=True)
    connection_status_enum.create(op.get_bind(), checkfirst=True)
    relation_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "data_sources",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("tenant_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("db_type", db_type_enum, nullable=False),
        sa.Column("host", sa.String(length=512), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False),
        sa.Column("database", sa.String(length=255), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("password_enc", sa.Text(), nullable=False),
        sa.Column("ssl_mode", sa.String(length=32), nullable=False, server_default="prefer"),
        sa.Column("extra_options", postgresql.JSONB(astext_type=sa.Text()), server_default="{}"),
        sa.Column("connection_status", connection_status_enum, nullable=False),
        sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sync_error", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", name="uq_data_sources_tenant_id"),
    )

    op.create_table(
        "schema_tables",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("data_source_id", sa.UUID(), nullable=False),
        sa.Column("schema_name", sa.String(length=255), nullable=False),
        sa.Column("table_name", sa.String(length=255), nullable=False),
        sa.Column("table_type", sa.String(length=64), nullable=False, server_default="table"),
        sa.Column("row_estimate", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "data_source_id", "schema_name", "table_name", name="uq_schema_tables_ds_schema_table"
        ),
    )

    op.create_table(
        "schema_columns",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("table_id", sa.UUID(), nullable=False),
        sa.Column("column_name", sa.String(length=255), nullable=False),
        sa.Column("data_type", sa.String(length=255), nullable=False),
        sa.Column("is_nullable", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_primary_key", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("sample_values", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.ForeignKeyConstraint(["table_id"], ["schema_tables.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("table_id", "column_name", name="uq_schema_columns_table_column"),
    )

    op.create_table(
        "schema_relations",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("data_source_id", sa.UUID(), nullable=False),
        sa.Column("from_table_id", sa.UUID(), nullable=False),
        sa.Column("from_column", sa.String(length=255), nullable=False),
        sa.Column("to_table_id", sa.UUID(), nullable=False),
        sa.Column("to_column", sa.String(length=255), nullable=False),
        sa.Column("relation_type", relation_type_enum, nullable=False),
        sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["from_table_id"], ["schema_tables.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["to_table_id"], ["schema_tables.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "schema_snapshots",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("data_source_id", sa.UUID(), nullable=False),
        sa.Column("snapshot_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["data_source_id"], ["data_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("schema_snapshots")
    op.drop_table("schema_relations")
    op.drop_table("schema_columns")
    op.drop_table("schema_tables")
    op.drop_table("data_sources")
    relation_type_enum.drop(op.get_bind(), checkfirst=True)
    connection_status_enum.drop(op.get_bind(), checkfirst=True)
    db_type_enum.drop(op.get_bind(), checkfirst=True)
