import { navigate } from "../router";
import { el } from "../ui/helpers";

export interface Me {
  email: string;
  tenant_name: string;
  site_url: string | null;
  widget_key: string;
  onboarding_complete: boolean;
  is_platform_admin?: boolean;
}

const NAV = [
  { path: "/admin", label: "Dashboard" },
  { path: "/admin/tenants", label: "Tenants" },
  { path: "/admin/users", label: "Users" },
];

export function renderAdminLayout(me: Me, content: HTMLElement, activePath: string) {
  const shell = el("div", "app-shell admin-shell");
  const sidebar = el("aside", "sidebar");
  const logoRow = el("div", "logo-row");
  const logo = el("img") as HTMLImageElement;
  logo.src = "/assets/logo-rag4all.svg";
  logo.alt = "RAG4All";
  logoRow.append(logo);
  sidebar.append(logoRow, el("div", "org", "Platform Admin"));

  NAV.forEach((item) => {
    const btn = el("button", `nav-item${activePath.startsWith(item.path) ? " active" : ""}`, item.label);
    btn.onclick = () => navigate(item.path);
    sidebar.appendChild(btn);
  });

  const main = el("div", "app-main");
  const topbar = el("div", "app-topbar");
  const menuBtn = el("button", "menu-btn", "☰");
  menuBtn.setAttribute("aria-label", "Toggle menu");
  menuBtn.onclick = () => sidebar.classList.toggle("open");
  const userArea = el("div");
  const logout = el("button", "btn btn-ghost btn-sm", "Log out");
  logout.onclick = () => {
    localStorage.removeItem("rag_platform_token");
    window.location.href = "/login";
  };
  userArea.append(el("span", "", me.email), logout);
  topbar.append(menuBtn, el("span", "admin-badge", "Admin"), userArea);

  const appContent = el("div", "app-content");
  appContent.appendChild(content);
  main.append(topbar, appContent);
  shell.append(sidebar, main);
  return shell;
}
