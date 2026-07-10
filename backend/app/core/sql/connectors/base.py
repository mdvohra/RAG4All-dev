from dataclasses import dataclass, field
from typing import Any


@dataclass
class ColumnInfo:
    name: str
    data_type: str
    is_nullable: bool = True
    is_primary_key: bool = False
    sample_values: list[Any] = field(default_factory=list)


@dataclass
class TableInfo:
    schema_name: str
    table_name: str
    table_type: str = "table"
    columns: list[ColumnInfo] = field(default_factory=list)
    row_estimate: int | None = None


@dataclass
class RelationInfo:
    from_schema: str
    from_table: str
    from_column: str
    to_schema: str
    to_table: str
    to_column: str
    relation_type: str = "fk"


@dataclass
class SchemaInfo:
    tables: list[TableInfo] = field(default_factory=list)
    relations: list[RelationInfo] = field(default_factory=list)


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    execution_ms: float


class BaseConnector:
    db_type: str = "postgres"
    dialect: str = "postgresql"

    def __init__(
        self,
        host: str,
        port: int,
        database: str,
        username: str,
        password: str,
        ssl_mode: str = "prefer",
        extra_options: dict | None = None,
    ):
        self.host = host
        self.port = port
        self.database = database
        self.username = username
        self.password = password
        self.ssl_mode = ssl_mode
        self.extra_options = extra_options or {}

    def test_connection(self) -> tuple[bool, str]:
        raise NotImplementedError

    def introspect_schema(self) -> SchemaInfo:
        raise NotImplementedError

    def execute_readonly(self, sql: str, max_rows: int = 500, timeout_sec: int = 30) -> QueryResult:
        raise NotImplementedError
