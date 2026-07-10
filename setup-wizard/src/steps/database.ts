import { getState } from "../state";
import { el } from "../ui/helpers";
import { DEFAULT_CONFIG } from "../config";

function authHeaders() {
  const config = getState().config || DEFAULT_CONFIG;
  return { Authorization: `Bearer ${config.apiKey}`, "Content-Type": "application/json" };
}

function apiUrl() {
  return (getState().config || DEFAULT_CONFIG).apiUrl.replace(/\/$/, "");
}

export function renderDatabasePanel(container: HTMLElement) {
  const card = el("div", "card");
  card.style.marginTop = "16px";
  card.append(
    el("h3", "", "Connect database (optional)"),
    el("p", "help-text", "Enable Text-to-SQL with PostgreSQL, MySQL, SQL Server, or Supabase."),
  );

  const typeSelect = el("select", "input") as HTMLSelectElement;
  ["postgres", "supabase", "mysql", "mssql"].forEach((t) => {
    const opt = el("option") as HTMLOptionElement;
    opt.value = t;
    opt.textContent = t;
    typeSelect.appendChild(opt);
  });
  const host = el("input", "input") as HTMLInputElement;
  host.placeholder = "db.example.com";
  const port = el("input", "input") as HTMLInputElement;
  port.type = "number";
  port.value = "5432";
  const database = el("input", "input") as HTMLInputElement;
  const username = el("input", "input") as HTMLInputElement;
  const password = el("input", "input") as HTMLInputElement;
  password.type = "password";
  const result = el("div");

  function body(extra: Record<string, unknown> = {}) {
    return {
      db_type: typeSelect.value,
      host: host.value.trim(),
      port: Number(port.value),
      database: database.value.trim(),
      username: username.value.trim(),
      password: password.value,
      ssl_mode: typeSelect.value === "supabase" ? "require" : "prefer",
      ...extra,
    };
  }

  const saveBtn = el("button", "btn btn-secondary", "Save");
  saveBtn.onclick = async () => {
    const r = await fetch(`${apiUrl()}/v1/data-sources`, {
      method: "PUT",
      headers: authHeaders(),
      body: JSON.stringify(body()),
    });
    const d = await r.json();
    result.innerHTML = r.ok ? `<span class="badge ok">Saved</span>` : `<span class="badge fail">${d.detail || "Failed"}</span>`;
  };

  const testBtn = el("button", "btn btn-secondary", "Test");
  testBtn.onclick = async () => {
    const r = await fetch(`${apiUrl()}/v1/data-sources/test`, {
      method: "POST",
      headers: authHeaders(),
      body: JSON.stringify(body()),
    });
    const d = await r.json();
    result.innerHTML = d.ok ? `<span class="badge ok">Connected</span>` : `<span class="badge fail">${d.message}</span>`;
  };

  const syncBtn = el("button", "btn btn-secondary", "Sync schema");
  syncBtn.onclick = async () => {
    syncBtn.textContent = "Syncing…";
    const r = await fetch(`${apiUrl()}/v1/data-sources/sync`, { method: "POST", headers: authHeaders() });
    const d = await r.json();
    syncBtn.textContent = "Sync schema";
    result.innerHTML = r.ok
      ? `<span class="badge ok">Synced</span> ${d.tables} tables`
      : `<span class="badge fail">${d.detail || "Failed"}</span>`;
  };

  const skip = el("button", "btn btn-ghost", "Skip");
  skip.type = "button";

  card.append(
    field("Type", typeSelect),
    field("Host", host),
    field("Port", port),
    field("Database", database),
    field("Username", username),
    field("Password", password),
    el("div", "btn-row").append(saveBtn, testBtn, syncBtn, skip) as HTMLElement,
    result,
  );
  container.appendChild(card);
}

function field(label: string, input: HTMLElement) {
  const f = el("div", "field");
  f.append(el("label", "", label), input);
  return f;
}
