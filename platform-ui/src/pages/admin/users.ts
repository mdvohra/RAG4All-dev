import { api } from "../../api";
import { renderAdminLayout, type Me } from "../../layouts/AdminLayout";
import { el } from "../../ui/helpers";
import { showToast } from "../../ui/toast";

interface UserRow {
  id: string;
  email: string;
  tenant_name: string;
  created_at: string | null;
}

export async function renderAdminUsers(me: Me) {
  const content = el("div");
  content.append(el("h1", "page-title", "Users"));

  const tableHost = el("div");
  content.appendChild(tableHost);
  await loadUsers(tableHost);

  return renderAdminLayout(me, content, "/admin/users");
}

async function loadUsers(host: HTMLElement) {
  host.innerHTML = "";
  const users = await api("/platform/users") as UserRow[];
  if (!users.length) {
    host.append(el("p", "empty-state", "No users yet"));
    return;
  }

  const table = el("table", "table");
  const head = el("tr");
  ["Email", "Tenant", "Created", "Actions"].forEach((h) => head.appendChild(el("th", "", h)));
  const thead = el("thead");
  thead.appendChild(head);
  const tbody = el("tbody");

  users.forEach((u) => {
    const tr = el("tr");
    const date = u.created_at ? new Date(u.created_at).toLocaleDateString() : "—";
    const actions = el("td");
    const resetBtn = el("button", "btn btn-secondary btn-sm", "Reset password");
    resetBtn.onclick = async () => {
      const pwd = prompt("New password (min 8 chars):");
      if (!pwd || pwd.length < 8) return;
      try {
        await api(`/platform/users/${u.id}`, {
          method: "PATCH",
          body: JSON.stringify({ password: pwd }),
        });
        showToast("Password updated");
      } catch (e) {
        showToast((e as Error).message, "error");
      }
    };
    const delBtn = el("button", "btn btn-danger btn-sm", "Delete");
    delBtn.style.marginLeft = "8px";
    delBtn.onclick = async () => {
      if (!confirm(`Delete user ${u.email}?`)) return;
      try {
        await api(`/platform/users/${u.id}`, { method: "DELETE" });
        showToast("Deleted");
        await loadUsers(host);
      } catch (e) {
        showToast((e as Error).message, "error");
      }
    };
    actions.append(resetBtn, delBtn);
    tr.append(el("td", "", u.email), el("td", "", u.tenant_name), el("td", "", date), actions);
    tbody.appendChild(tr);
  });

  table.append(thead, tbody);
  host.appendChild(table);
}
