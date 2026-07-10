import { api } from "../api";
import type { TenantContext } from "../api/tenant-context";
import {
  dataSourcesPath,
  dataSourcesSyncPath,
  dataSourcesTestPath,
} from "../api/tenant-context";
import { renderAppLayout, type Me } from "../layouts/AppLayout";
import { el } from "../ui/helpers";
import { showToast } from "../ui/toast";

interface DataSource {
  id?: string;
  name?: string;
  db_type: string;
  host: string;
  port: number;
  database: string;
  username: string;
  password_set?: boolean;
  ssl_mode: string;
  connection_status?: string;
  last_tested_at?: string | null;
  last_synced_at?: string | null;
  sync_error?: string | null;
}

interface SchemaStats {
  tables: number;
  columns: number;
  relations: number;
}

const DB_TYPES = [
  { id: "postgres", label: "PostgreSQL" },
  { id: "supabase", label: "Supabase" },
  { id: "mysql", label: "MySQL" },
  { id: "mssql", label: "SQL Server" },
];

const DEFAULT_PORTS: Record<string, number> = {
  postgres: 5432,
  supabase: 5432,
  mysql: 3306,
  mssql: 1433,
};

export function buildDatabaseForm(container: HTMLElement, opts: { compact?: boolean; ctx?: TenantContext } = {}) {
  const ctx = opts.ctx;
  const dsPath = dataSourcesPath(ctx);
  const testPath = dataSourcesTestPath(ctx);
  const syncPath = dataSourcesSyncPath(ctx);

  const typeSelect = el("select", "input") as HTMLSelectElement;
  DB_TYPES.forEach((t) => {
    const opt = el("option") as HTMLOptionElement;
    opt.value = t.id;
    opt.textContent = t.label;
    typeSelect.appendChild(opt);
  });

  const hostInput = el("input", "input") as HTMLInputElement;
  hostInput.placeholder = "db.example.com";
  const portInput = el("input", "input") as HTMLInputElement;
  portInput.type = "number";
  portInput.value = "5432";
  const dbInput = el("input", "input") as HTMLInputElement;
  dbInput.placeholder = "mydb";
  const userInput = el("input", "input") as HTMLInputElement;
  const passInput = el("input", "input") as HTMLInputElement;
  passInput.type = "password";
  passInput.placeholder = "Leave blank to keep existing";
  const sslSelect = el("select", "input") as HTMLSelectElement;
  ["prefer", "require", "disable"].forEach((v) => {
    const opt = el("option") as HTMLOptionElement;
    opt.value = v;
    opt.textContent = v;
    sslSelect.appendChild(opt);
  });

  const statusBadge = el("span", "badge pending", "Not connected");
  const statsEl = el("div", "help-text");
  const testResult = el("div");

  typeSelect.onchange = () => {
    portInput.value = String(DEFAULT_PORTS[typeSelect.value] || 5432);
  };

  function fillForm(ds: DataSource | null) {
    if (!ds) return;
    typeSelect.value = ds.db_type || "postgres";
    hostInput.value = ds.host || "";
    portInput.value = String(ds.port || DEFAULT_PORTS[ds.db_type] || 5432);
    dbInput.value = ds.database || "";
    userInput.value = ds.username || "";
    sslSelect.value = ds.ssl_mode || "prefer";
    const st = ds.connection_status || "disconnected";
    statusBadge.className = `badge ${st === "connected" ? "ok" : st === "error" ? "fail" : "pending"}`;
    statusBadge.textContent = st === "connected" ? "Connected" : st === "error" ? "Error" : "Not connected";
  }

  function body(): Record<string, unknown> {
    const data: Record<string, unknown> = {
      db_type: typeSelect.value,
      host: hostInput.value.trim(),
      port: Number(portInput.value),
      database: dbInput.value.trim(),
      username: userInput.value.trim(),
      ssl_mode: sslSelect.value,
    };
    if (passInput.value.trim()) data.password = passInput.value.trim();
    return data;
  }

  let passwordSet = false;

  async function load() {
    try {
      const res = await api(dsPath) as { data_source: DataSource | null; schema_stats: SchemaStats | null };
      fillForm(res.data_source);
      passwordSet = !!res.data_source?.password_set;
      if (res.schema_stats) {
        statsEl.textContent = `Schema: ${res.schema_stats.tables} tables, ${res.schema_stats.columns} columns, ${res.schema_stats.relations} relations`;
      }
      if (res.data_source?.last_synced_at) {
        statsEl.textContent += ` · Last synced ${new Date(res.data_source.last_synced_at).toLocaleString()}`;
      }
      if (res.data_source?.sync_error) {
        testResult.innerHTML = `<span class="badge fail">Sync error</span> ${res.data_source.sync_error}`;
      }
    } catch {
      /* no data source yet */
    }
  }

  const saveBtn = el("button", "btn btn-primary", "Save connection");
  saveBtn.onclick = async () => {
    try {
      const payload = body();
      if (!payload.host || !payload.database || !payload.username) {
        showToast("Host, database, and username are required", "error");
        return;
      }
      if (!passInput.value.trim() && !opts.compact) {
        const cur = await api(dsPath) as { data_source: DataSource | null };
        if (!cur.data_source?.password_set) {
          showToast("Password is required", "error");
          return;
        }
      }
      await api(dsPath, { method: "PUT", body: JSON.stringify(payload) });
      showToast("Saved");
      await load();
    } catch (e) {
      showToast((e as Error).message, "error");
    }
  };

  const testBtn = el("button", "btn btn-secondary", "Test connection");
  testBtn.onclick = async () => {
    const payload = body();
    if (!payload.password && !passwordSet) {
      showToast("Enter password to test", "error");
      return;
    }
    if (!payload.password) delete payload.password;
    testBtn.disabled = true;
    try {
      const res = await api(testPath, {
        method: "POST",
        body: JSON.stringify(payload),
      }) as { ok: boolean; message: string };
      testResult.innerHTML = res.ok
        ? `<span class="badge ok">Connected</span> ${res.message}`
        : `<span class="badge fail">Failed</span> ${res.message}`;
      if (res.ok) {
        statusBadge.className = "badge ok";
        statusBadge.textContent = "Connected";
      }
    } catch (e) {
      showToast((e as Error).message, "error");
    }
    testBtn.disabled = false;
  };

  const syncBtn = el("button", "btn btn-secondary", "Sync schema");
  syncBtn.onclick = async () => {
    syncBtn.disabled = true;
    syncBtn.textContent = "Syncing…";
    try {
      const res = await api(syncPath, { method: "POST" }) as { tables: number; columns: number; relations: number };
      showToast(`Synced ${res.tables} tables`);
      await load();
    } catch (e) {
      showToast((e as Error).message, "error");
    }
    syncBtn.disabled = false;
    syncBtn.textContent = "Sync schema";
  };

  const statusRow = el("p", "help-text");
  statusRow.append("Status: ", statusBadge);
  const actions = el("div");
  actions.append(saveBtn, testBtn, syncBtn);

  container.append(
    el("p", "help-text", "Connect a read-only database for Text-to-SQL. PostgreSQL is recommended."),
    field("Database type", typeSelect),
    field("Host", hostInput),
    field("Port", portInput),
    field("Database", dbInput),
    field("Username", userInput),
    field("Password", passInput),
    field("SSL mode", sslSelect),
    statusRow,
    statsEl,
    actions,
    testResult,
  );

  const hint = el("p", "help-text", "Supabase: use your project host and enable SSL require.");
  container.appendChild(hint);

  void load();
  return { load, fillForm };
}

export function renderDatabaseContent(ctx?: TenantContext) {
  const content = el("div");
  if (!ctx?.tenantId) {
    content.append(el("h1", "page-title", "Database"));
  }
  const card = el("div", ctx?.tenantId ? "" : "card");
  buildDatabaseForm(card, { ctx });
  content.appendChild(card);
  return content;
}

export async function renderDatabase(me: Me) {
  const content = renderDatabaseContent();
  return renderAppLayout(me, content, "/app/database");
}

function field(label: string, input: HTMLElement) {
  const f = el("div", "field");
  f.append(el("label", "", label), input);
  return f;
}
