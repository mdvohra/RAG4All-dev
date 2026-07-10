import { api } from "../../api";
import type { TenantContext } from "../../api/tenant-context";
import { renderAdminLayout, type Me } from "../../layouts/AdminLayout";
import { navigate } from "../../router";
import { renderDocumentsContent } from "../documents";
import { renderDatabaseContent } from "../database";
import { renderSettingsContent } from "../settings";
import { el } from "../../ui/helpers";
import { showToast } from "../../ui/toast";

interface TenantDetail {
  id: string;
  name: string;
  site_url: string | null;
  status: string;
  widget_key: string;
  stats: { users: number; messages: number; documents: number; conversations: number };
}

export async function renderAdminTenantDetail(me: Me, tenantId: string) {
  const tenant = await api(`/platform/tenants/${tenantId}`) as TenantDetail;
  const ctx: TenantContext = { tenantId };

  const content = el("div");
  const back = el("button", "btn btn-ghost btn-sm", "← Back to tenants");
  back.onclick = () => navigate("/admin/tenants");
  content.append(back, el("h1", "page-title", tenant.name));

  const meta = el("div", "toolbar");
  meta.append(
    el("span", "help-text", `Status: ${tenant.status}`),
    el("span", "help-text", ` · Widget: ${tenant.widget_key}`),
  );
  content.appendChild(meta);

  const tabs = el("div", "tabs");
  const panelHost = el("div");
  const panels: Record<string, HTMLElement> = {};
  let active = "overview";

  ["overview", "users", "documents", "database", "settings"].forEach((tabId) => {
    const labels: Record<string, string> = {
      overview: "Overview",
      users: "Users",
      documents: "Documents",
      database: "Database",
      settings: "Settings",
    };
    const tab = el("button", `tab${active === tabId ? " active" : ""}`, labels[tabId]);
    tab.onclick = () => switchTab(tabId);
    tabs.appendChild(tab);
    panels[tabId] = el("div", `tab-panel card${tabId !== active ? " hidden" : ""}`);
    panelHost.appendChild(panels[tabId]);
  });

  function switchTab(tabId: string) {
    active = tabId;
    tabs.querySelectorAll(".tab").forEach((t, i) => {
      t.className = `tab${["overview", "users", "documents", "database", "settings"][i] === tabId ? " active" : ""}`;
    });
    panelHost.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
    panels[tabId].classList.remove("hidden");
  }

  await renderOverviewPanel(panels.overview, tenant);
  await renderUsersPanel(panels.users, tenantId);
  panels.documents.appendChild(await renderDocumentsContent(ctx));
  panels.database.appendChild(renderDatabaseContent(ctx));
  panels.settings.appendChild(await renderSettingsContent(me, ctx));

  content.append(tabs, panelHost);
  return renderAdminLayout(me, content, "/admin/tenants");
}

async function renderOverviewPanel(host: HTMLElement, tenant: TenantDetail) {
  host.innerHTML = "";
  const overview = await api(`/platform/tenants/${tenant.id}/overview`) as {
    documents_total: number;
    documents_ready: number;
    health: { llm: boolean };
    onboarding_complete: boolean;
  };

  const grid = el("div", "stat-grid");
  [
    ["Users", tenant.stats.users],
    ["Messages", tenant.stats.messages],
    ["Documents", overview.documents_total],
    ["Ready docs", overview.documents_ready],
  ].forEach(([label, value]) => {
    const card = el("div", "stat-card");
    card.append(el("div", "stat-label", String(label)), el("div", "stat-value", String(value)));
    grid.appendChild(card);
  });
  host.appendChild(grid);

  const statusSelect = el("select", "input") as HTMLSelectElement;
  ["active", "suspended"].forEach((s) => {
    const opt = el("option") as HTMLOptionElement;
    opt.value = s;
    opt.textContent = s;
    if (tenant.status === s) opt.selected = true;
    statusSelect.appendChild(opt);
  });
  const saveStatus = el("button", "btn btn-secondary", "Update status");
  saveStatus.onclick = async () => {
    try {
      await api(`/platform/tenants/${tenant.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: statusSelect.value }),
      });
      showToast("Status updated");
    } catch (e) {
      showToast((e as Error).message, "error");
    }
  };
  host.append(el("h3", "", "Tenant status"), statusSelect, saveStatus);

  const llmBadge = overview.health.llm
    ? el("span", "badge ok", "LLM OK")
    : el("span", "badge fail", "LLM not configured");
  host.append(el("p", "help-text", "Health: "), llmBadge);
}

async function renderUsersPanel(host: HTMLElement, tenantId: string) {
  host.innerHTML = "";
  host.append(el("h2", "", "Users"));

  const emailInput = el("input", "input") as HTMLInputElement;
  emailInput.type = "email";
  emailInput.placeholder = "Email";
  const passInput = el("input", "input") as HTMLInputElement;
  passInput.type = "password";
  passInput.placeholder = "Password";
  const addBtn = el("button", "btn btn-primary", "Add user");
  addBtn.onclick = async () => {
    try {
      await api("/platform/users", {
        method: "POST",
        body: JSON.stringify({
          email: emailInput.value.trim(),
          password: passInput.value,
          tenant_id: tenantId,
        }),
      });
      showToast("User created");
      emailInput.value = "";
      passInput.value = "";
      await loadTenantUsers(listHost, tenantId);
    } catch (e) {
      showToast((e as Error).message, "error");
    }
  };
  host.append(field("Email", emailInput), field("Password", passInput), addBtn);

  const listHost = el("div");
  listHost.style.marginTop = "16px";
  host.appendChild(listHost);
  await loadTenantUsers(listHost, tenantId);
}

async function loadTenantUsers(host: HTMLElement, tenantId: string) {
  host.innerHTML = "";
  const users = await api(`/platform/tenants/${tenantId}/users`) as Array<{ id: string; email: string }>;
  if (!users.length) {
    host.append(el("p", "empty-state", "No users for this tenant"));
    return;
  }
  users.forEach((u) => {
    const row = el("div", "toolbar");
    row.append(el("span", "", u.email));
    const del = el("button", "btn btn-danger btn-sm", "Delete");
    del.onclick = async () => {
      if (!confirm(`Delete ${u.email}?`)) return;
      await api(`/platform/users/${u.id}`, { method: "DELETE" });
      showToast("Deleted");
      await loadTenantUsers(host, tenantId);
    };
    row.appendChild(del);
    host.appendChild(row);
  });
}

function field(label: string, input: HTMLElement) {
  const f = el("div", "field");
  f.append(el("label", "", label), input);
  return f;
}
