from app.core.sql.connectors.base import SchemaInfo


def build_schema_text(schema: SchemaInfo) -> str:
    lines: list[str] = []
    for table in schema.tables:
        qualified = f"{table.schema_name}.{table.table_name}" if table.schema_name else table.table_name
        col_parts = []
        for col in table.columns:
            flags = []
            if col.is_primary_key:
                flags.append("PK")
            if not col.is_nullable:
                flags.append("NOT NULL")
            flag_str = f" ({', '.join(flags)})" if flags else ""
            col_parts.append(f"  - {col.name}: {col.data_type}{flag_str}")
        lines.append(f"Table: {qualified}")
        lines.extend(col_parts)
        lines.append("")

    if schema.relations:
        lines.append("Relations:")
        for rel in schema.relations:
            lines.append(
                f"  - {rel.from_schema}.{rel.from_table}.{rel.from_column} "
                f"-> {rel.to_schema}.{rel.to_table}.{rel.to_column} ({rel.relation_type})"
            )
    return "\n".join(lines)


def build_snapshot_json(schema: SchemaInfo) -> dict:
    return {
        "schema_text": build_schema_text(schema),
        "tables": [
            {
                "schema": t.schema_name,
                "name": t.table_name,
                "columns": [
                    {
                        "name": c.name,
                        "type": c.data_type,
                        "nullable": c.is_nullable,
                        "primary_key": c.is_primary_key,
                    }
                    for c in t.columns
                ],
            }
            for t in schema.tables
        ],
        "relations": [
            {
                "from": f"{r.from_schema}.{r.from_table}.{r.from_column}",
                "to": f"{r.to_schema}.{r.to_table}.{r.to_column}",
                "type": r.relation_type,
            }
            for r in schema.relations
        ],
    }
