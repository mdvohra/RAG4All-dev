from typing import Literal, TypedDict


class Text2SQLState(TypedDict, total=False):
    question: str
    schema_context: str
    dialect: str
    attempts: int
    max_retries: int
    generated_sql: str | None
    last_sql: str | None
    last_error: str | None
    validation_error: str | None
    execution_error: str | None
    rows: list[dict] | None
    answer: str | None
    tenant_id: str
    conversation_id: str


class OrchestratorState(TypedDict, total=False):
    message: str
    mode: str
    route: Literal["general", "rag", "text2sql"]
    has_data_source: bool
    schema_context: str
    dialect: str
