import { api } from "../../api";
import { renderAdminLayout, type Me } from "../../layouts/AdminLayout";
import { navigate } from "../../router";
import { el } from "../../ui/helpers";
import { showToast } from "../../ui/toast";

interface TenantRow {
  id: string;
  name: string;
  site_url: string | null;
  status: string;
  stats: { users: number; messages: number; documents: number };
}

export async function renderAdminTenants(me: Me) {
  const content = el("div");
  content.append(el("h1", "page-title", "Tenants"));

  const createRow = el("div", "toolbar");
  const nameInput = el("input", "input") as HTMLInputElement;
  nameInput.placeholder = "Organization name";
  const createBtn = el("button", "btn btn-primary", "Create tenant");
  createBtn.onclick = async () => {
    if (!nameInput.value.trim()) {
      showToast("Name required", "error");
      return;
    }
    try {
      const res = await api("/platform/tenants", {
        method: "POST",
        body: JSON.stringify({ name: nameInput.value.trim() }),
      }) as { api_key?: string };
      showToast("Tenant created");
      if (res.api_key) {
        showToast(`API key (save now): ${res.api_key}`);
      }
      nameInput.value = "";
      await loadTable(tableHost);
    } catch (e) {
      showToast((e as Error).message, "error");
    }
  };
  createRow.append(nameInput, createBtn);
  content.appendChild(createRow);

  const tableHost = el("div");
  tableHost.style.marginTop = "16px";
  content.appendChild(tableHost);
  await loadTable(tableHost);

  return renderAdminLayout(me, content, "/admin/tenants");
}

async function loadTable(host: HTMLElement) {
  host.innerHTML = "";
  const tenants = await api("/platform/tenants") as TenantRow[];
  if (!tenants.length) {
    host.append(el("p", "empty-state", "No tenants yet"));
    return;
  }

  const table = el("table", "table");
  const head = el("tr");
  ["Name", "Status", "Users", "Messages", "Docs", "Actions"].forEach((h) => head.appendChild(el("th", "", h)));
  const thead = el("thead");
  thead.appendChild(head);
  const tbody = el("tbody");

  tenants.forEach((t) => {
    const tr = el("tr");
    const statusCell = el("td");
    statusCell.innerHTML = `<span class="badge ${t.status === "active" ? "ok" : "fail"}">${t.status}</span>`;
    const actions = el("td");
    const open = el("button", "btn btn-secondary btn-sm", "Manage");
    open.onclick = () => navigate(`/admin/tenants/${t.id}`);
    actions.appendChild(open);
    tr.append(
      el("td", "", t.name),
      statusCell,
      el("td", "", String(t.stats.users)),
      el("td", "", String(t.stats.messages)),
      el("td", "", String(t.stats.documents)),
      actions,
    );
    tbody.appendChild(tr);
  });

  table.append(thead, tbody);
  host.appendChild(table);
}
