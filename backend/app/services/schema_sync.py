from datetime import datetime, timezone

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.sql.connectors.factory import get_connector_for_data_source
from app.core.sql.introspection import build_snapshot_json
from app.models import (
    ConnectionStatus,
    DataSource,
    RelationType,
    SchemaColumn,
    SchemaRelation,
    SchemaSnapshot,
    SchemaTable,
)


async def sync_data_source_schema(db: AsyncSession, ds: DataSource) -> dict:
    connector = get_connector_for_data_source(ds)
    schema_info = connector.introspect_schema()

    await db.execute(delete(SchemaRelation).where(SchemaRelation.data_source_id == ds.id))
    await db.execute(delete(SchemaColumn).where(
        SchemaColumn.table_id.in_(
            select(SchemaTable.id).where(SchemaTable.data_source_id == ds.id)
        )
    ))
    await db.execute(delete(SchemaTable).where(SchemaTable.data_source_id == ds.id))
    await db.execute(delete(SchemaSnapshot).where(SchemaSnapshot.data_source_id == ds.id))

    table_id_map: dict[tuple[str, str], SchemaTable] = {}
    for table in schema_info.tables:
        row = SchemaTable(
            data_source_id=ds.id,
            schema_name=table.schema_name,
            table_name=table.table_name,
            table_type=table.table_type,
            row_estimate=table.row_estimate,
        )
        db.add(row)
        await db.flush()
        table_id_map[(table.schema_name, table.table_name)] = row
        for col in table.columns:
            db.add(
                SchemaColumn(
                    table_id=row.id,
                    column_name=col.name,
                    data_type=col.data_type,
                    is_nullable=col.is_nullable,
                    is_primary_key=col.is_primary_key,
                    sample_values=col.sample_values or None,
                )
            )

    for rel in schema_info.relations:
        from_table = table_id_map.get((rel.from_schema, rel.from_table))
        to_table = table_id_map.get((rel.to_schema, rel.to_table))
        if from_table and to_table:
            db.add(
                SchemaRelation(
                    data_source_id=ds.id,
                    from_table_id=from_table.id,
                    from_column=rel.from_column,
                    to_table_id=to_table.id,
                    to_column=rel.to_column,
                    relation_type=RelationType.fk if rel.relation_type == "fk" else RelationType.inferred,
                )
            )

    snapshot_data = build_snapshot_json(schema_info)
    result = await db.execute(
        select(SchemaSnapshot.version)
        .where(SchemaSnapshot.data_source_id == ds.id)
        .order_by(SchemaSnapshot.version.desc())
        .limit(1)
    )
    prev_version = result.scalar_one_or_none() or 0
    db.add(
        SchemaSnapshot(
            data_source_id=ds.id,
            snapshot_json=snapshot_data,
            version=prev_version + 1,
        )
    )

    ds.last_synced_at = datetime.now(timezone.utc)
    ds.sync_error = None
    await db.flush()

    return {
        "tables": len(schema_info.tables),
        "columns": sum(len(t.columns) for t in schema_info.tables),
        "relations": len(schema_info.relations),
        "synced_at": ds.last_synced_at.isoformat(),
    }


async def get_latest_schema_context(db: AsyncSession, ds: DataSource) -> str:
    result = await db.execute(
        select(SchemaSnapshot)
        .where(SchemaSnapshot.data_source_id == ds.id)
        .order_by(SchemaSnapshot.version.desc())
        .limit(1)
    )
    snap = result.scalar_one_or_none()
    if not snap:
        return ""
    return snap.snapshot_json.get("schema_text", "")
