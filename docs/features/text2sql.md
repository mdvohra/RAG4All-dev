# Text-to-SQL

Connect a **read-only** external database so your chatbot can answer analytical questions with generated SQL, alongside document RAG.

## Supported databases

| Type | Notes |
|------|--------|
| PostgreSQL | Recommended default |
| Supabase | Treated as PostgreSQL with SSL required |
| MySQL | Via `pymysql` |
| SQL Server | ODBC Driver 18 included in API/worker Docker image |

## Setup

1. Open **Database** in the platform UI (or setup wizard / admin UI for self-hosted).
2. Enter connection details and click **Test connection**.
3. Click **Sync schema** to introspect tables, columns, and foreign keys.
4. Ask data questions in chat — the orchestrator routes to Text-to-SQL when appropriate.

## Read-only database user

### PostgreSQL / Supabase

```sql
CREATE USER rag_readonly WITH PASSWORD 'your_password';
GRANT CONNECT ON DATABASE your_db TO rag_readonly;
GRANT USAGE ON SCHEMA public TO rag_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO rag_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO rag_readonly;
```

### MySQL

```sql
CREATE USER 'rag_readonly'@'%' IDENTIFIED BY 'your_password';
GRANT SELECT ON your_db.* TO 'rag_readonly'@'%';
FLUSH PRIVILEGES;
```

### SQL Server

Use a read-only login — the app only runs `SELECT` (with `WHERE`, `JOIN`, etc.); no writes.

```sql
CREATE LOGIN rag_readonly WITH PASSWORD = 'your_password';
CREATE USER rag_readonly FOR LOGIN rag_readonly;
ALTER ROLE db_datareader ADD MEMBER rag_readonly;
```

The API Docker image ships with **ODBC Driver 18 for SQL Server** (`msodbcsql18`). Rebuild the image after pulling this change:

```bash
docker compose build api worker
```

## Environment variables

```env
TEXT2SQL_ENABLED=true
TEXT2SQL_MAX_RETRIES=4
TEXT2SQL_MAX_ROWS=500
TEXT2SQL_QUERY_TIMEOUT_SEC=30
TEXT2SQL_SHOW_SQL_TO_USER=true
ORCHESTRATOR_MODE=hybrid
```

## Security

- Only `SELECT` queries are allowed (validated with `sqlparse`).
- Credentials are encrypted at rest (Fernet).
- Query row limits and timeouts are enforced per request.
- Use a dedicated read-only DB user in production.

## Schema sync

Click **Sync schema** after schema changes. The API stores table/column/FK metadata and a text snapshot used as LLM context for SQL generation.

Migrations run automatically on API startup via `alembic upgrade head`.
