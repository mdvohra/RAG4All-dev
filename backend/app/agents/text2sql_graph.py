import json
import re
import uuid
from typing import Any, Literal

from langgraph.graph import END, StateGraph

from app.agents.llm_adapter import get_langchain_chat_model
from app.agents.prompts import SQL_GENERATION_PROMPT, SQL_RETRY_PROMPT, SUMMARIZE_PROMPT
from app.agents.state import Text2SQLState
from app.config import settings
from app.core.sql.connectors.factory import get_connector_for_data_source
from app.core.sql.executor import SQLExecutionError, SQLValidationError, execute_readonly_query
from app.core.sql.validator import validate_sql
from app.models import DataSource, Tenant
from app.services.chat_trace import format_langchain_prompt, trace_chat_step


def _extract_sql(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```\w*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    return text.strip().rstrip(";")


def _build_text2sql_graph(tenant: Tenant, ds: DataSource):
    llm = get_langchain_chat_model(tenant)
    connector = get_connector_for_data_source(ds)
    dialect = connector.dialect

    async def generate_sql(state: Text2SQLState) -> dict:
        attempts = state.get("attempts", 0) + 1
        conv_id = uuid.UUID(state["conversation_id"]) if state.get("conversation_id") else None
        if state.get("last_sql") and state.get("last_error"):
            variables = {
                "schema_context": state["schema_context"],
                "question": state["question"],
                "last_sql": state["last_sql"],
                "last_error": state["last_error"],
                "dialect": dialect,
            }
            combined = format_langchain_prompt(SQL_RETRY_PROMPT, variables)
            chain = SQL_RETRY_PROMPT | llm
            resp = await chain.ainvoke(variables)
            prompt_name = "SQL_RETRY_PROMPT"
        else:
            variables = {
                "schema_context": state["schema_context"],
                "question": state["question"],
                "dialect": dialect,
                "history": [],
            }
            combined = format_langchain_prompt(SQL_GENERATION_PROMPT, variables)
            chain = SQL_GENERATION_PROMPT | llm
            resp = await chain.ainvoke(variables)
            prompt_name = "SQL_GENERATION_PROMPT"
        sql = _extract_sql(resp.content if hasattr(resp, "content") else str(resp))
        await trace_chat_step(
            None,
            conv_id,
            "text2sql.generate_sql",
            question=state["question"],
            route="text2sql",
            prompt_name=prompt_name,
            combined_prompt=combined,
            llm_response=sql,
            sql=sql,
            extra={"attempt": attempts},
        )
        return {
            "attempts": attempts,
            "generated_sql": sql,
            "last_sql": sql,
            "validation_error": None,
            "execution_error": None,
            "rows": None,
            "last_error": None,
        }

    async def validate_and_execute(state: Text2SQLState) -> dict:
        sql = state.get("generated_sql") or ""
        conv_id = uuid.UUID(state["conversation_id"]) if state.get("conversation_id") else None
        ok, err = validate_sql(sql)
        if not ok:
            await trace_chat_step(
                None,
                conv_id,
                "text2sql.validate.failed",
                question=state["question"],
                sql=sql,
                extra={"error": err},
            )
            return {"validation_error": err, "last_error": err, "rows": None}
        try:
            result = execute_readonly_query(connector, sql)
            await trace_chat_step(
                None,
                conv_id,
                "text2sql.execute.success",
                question=state["question"],
                sql=sql,
                extra={"row_count": len(result.rows)},
            )
            return {"rows": result.rows, "execution_error": None, "last_error": None}
        except (SQLValidationError, SQLExecutionError) as e:
            await trace_chat_step(
                None,
                conv_id,
                "text2sql.execute.failed",
                question=state["question"],
                sql=sql,
                extra={"error": str(e)},
            )
            return {"execution_error": str(e), "last_error": str(e), "rows": None}

    async def summarize_answer(state: Text2SQLState) -> dict:
        rows = state.get("rows") or []
        conv_id = uuid.UUID(state["conversation_id"]) if state.get("conversation_id") else None
        variables = {
            "question": state["question"],
            "sql": state.get("generated_sql", ""),
            "row_count": len(rows),
            "results": json.dumps(rows[:20], default=str),
        }
        combined = format_langchain_prompt(SUMMARIZE_PROMPT, variables)
        chain = SUMMARIZE_PROMPT | llm
        resp = await chain.ainvoke(variables)
        answer = resp.content if hasattr(resp, "content") else str(resp)
        await trace_chat_step(
            None,
            conv_id,
            "text2sql.summarize",
            question=state["question"],
            route="text2sql",
            prompt_name="SUMMARIZE_PROMPT",
            combined_prompt=combined,
            llm_response=answer,
            answer=answer,
            sql=state.get("generated_sql", ""),
            extra={"row_count": len(rows)},
        )
        return {"answer": answer}

    async def fail_gracefully(state: Text2SQLState) -> dict:
        err = state.get("last_error") or state.get("validation_error") or state.get("execution_error")
        return {
            "answer": (
                "I couldn't run a query to answer that after several attempts. "
                f"{'Last error: ' + err if err else 'Please try rephrasing your question.'}"
            )
        }

    def route_after_execute(state: Text2SQLState) -> Literal["summarize_answer", "retry_or_fail"]:
        if state.get("rows") is not None:
            return "summarize_answer"
        return "retry_or_fail"

    def route_retry_or_fail(state: Text2SQLState) -> Literal["generate_sql", "fail_gracefully"]:
        if state.get("attempts", 0) >= state.get("max_retries", settings.text2sql_max_retries):
            return "fail_gracefully"
        return "generate_sql"

    graph = StateGraph(Text2SQLState)
    graph.add_node("generate_sql", generate_sql)
    graph.add_node("validate_and_execute", validate_and_execute)
    graph.add_node("summarize_answer", summarize_answer)
    graph.add_node("fail_gracefully", fail_gracefully)

    graph.set_entry_point("generate_sql")
    graph.add_edge("generate_sql", "validate_and_execute")
    graph.add_conditional_edges(
        "validate_and_execute",
        route_after_execute,
        {"summarize_answer": "summarize_answer", "retry_or_fail": "retry_or_fail"},
    )

    async def retry_or_fail(state: Text2SQLState) -> dict:
        return {}

    graph.add_node("retry_or_fail", retry_or_fail)
    graph.add_conditional_edges(
        "retry_or_fail",
        route_retry_or_fail,
        {"generate_sql": "generate_sql", "fail_gracefully": "fail_gracefully"},
    )
    graph.add_edge("summarize_answer", END)
    graph.add_edge("fail_gracefully", END)

    return graph.compile()


_graph_cache: dict[str, Any] = {}


def get_text2sql_graph(tenant: Tenant, ds: DataSource):
    key = f"{tenant.id}:{ds.id}"
    if key not in _graph_cache:
        _graph_cache[key] = _build_text2sql_graph(tenant, ds)
    return _graph_cache[key]
