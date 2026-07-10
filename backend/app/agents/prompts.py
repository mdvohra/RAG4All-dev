from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

SQL_GENERATION_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """You are a SQL expert. Generate a single {dialect} SELECT query to answer the user's question.
Rules:
- Use ONLY tables and columns from the schema below
- SELECT or WITH ... SELECT only — no INSERT, UPDATE, DELETE, DROP
- Use exact table/column names from the schema
- Qualify tables with schema name when needed
- Return ONLY the SQL query, no markdown fences or explanation""",
        ),
        ("human", "Schema:\n{schema_context}\n\nQuestion: {question}"),
        MessagesPlaceholder("history"),
    ]
)

SQL_RETRY_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """You are a SQL expert. The previous query failed. Fix it.
Rules: single SELECT only, use exact schema names, {dialect} dialect.
Return ONLY the corrected SQL.""",
        ),
        ("human", "Schema:\n{schema_context}\n\nQuestion: {question}"),
        ("ai", "{last_sql}"),
        ("human", "Error: {last_error}\n\nFix the query."),
    ]
)

SUMMARIZE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "Summarize query results in clear natural language. Be concise and accurate. "
            "If results are empty, say no matching data was found.",
        ),
        (
            "human",
            "Question: {question}\nSQL: {sql}\nResults ({row_count} rows):\n{results}",
        ),
    ]
)

ROUTE_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """Classify the user message into exactly one route:
- general: greetings, chit-chat, opinions, non-data questions
- rag: questions about documents, policies, uploaded files, knowledge base content
- text2sql: analytical/data questions requiring database queries (counts, totals, trends, lists from live data)

Reply with ONLY one word: general, rag, or text2sql""",
        ),
        ("human", "{message}"),
    ]
)
