import "./styles/main.css";
import { api, getToken, setToken } from "./api";
import { renderAdminLayout, type Me as AdminMe } from "./layouts/AdminLayout";
import { renderAppLayout, type Me } from "./layouts/AppLayout";
import { renderAdminDashboard } from "./pages/admin/dashboard";
import { renderAdminTenants } from "./pages/admin/tenants";
import { renderAdminTenantDetail } from "./pages/admin/tenant-detail";
import { renderAdminUsers } from "./pages/admin/users";
import { renderDatabase } from "./pages/database";
import { renderDocuments } from "./pages/documents";
import { renderEmbed } from "./pages/embed";
import { renderHome } from "./pages/home";
import { destroyLanding, renderLanding } from "./pages/landing";
import { renderLogin } from "./pages/login";
import { renderSignup } from "./pages/signup";
import { renderSetup } from "./pages/setup";
import { renderChannels } from "./pages/channels";
import { renderSettings } from "./pages/settings";
import { getPath, initRouter, navigate, register } from "./router";

const app = document.getElementById("app")!;

function mount(node: HTMLElement) {
  destroyLanding();
  app.innerHTML = "";
  app.appendChild(node);
}

async function loadMe(): Promise<Me | null> {
  if (!getToken()) return null;
  try {
    return await api("/auth/me") as Me;
  } catch {
    setToken(null);
    return null;
  }
}

function isAdmin(me: Me): boolean {
  return !!me.is_platform_admin;
}

async function renderAppPage(renderFn: (me: Me) => HTMLElement | Promise<HTMLElement>) {
  const me = await loadMe();
  if (!me) {
    navigate("/login", true);
    return;
  }
  if (isAdmin(me)) {
    navigate("/admin", true);
    return;
  }
  const node = await renderFn(me);
  mount(node);
}

async function renderAdminPage(renderFn: (me: AdminMe) => HTMLElement | Promise<HTMLElement>) {
  const me = await loadMe();
  if (!me) {
    navigate("/login", true);
    return;
  }
  if (!isAdmin(me)) {
    navigate("/app", true);
    return;
  }
  try {
    const node = await renderFn(me);
    mount(node);
  } catch (e) {
    const { showToast } = await import("./ui/toast");
    showToast((e as Error).message || "Failed to load page", "error");
  }
}

register("/", () => mount(renderLanding()));
register("/login", () => mount(renderLogin()));
register("/signup", () => mount(renderSignup()));
register("/app", () => renderAppPage(async (me) => await renderHome(me)));
register("/app/setup", () => renderAppPage(async (me) => await renderSetup(me)));
register("/app/documents", () => renderAppPage(async (me) => await renderDocuments(me)));
register("/app/database", () => renderAppPage(async (me) => await renderDatabase(me)));
register("/app/embed", () => renderAppPage(async (me) => await renderEmbed(me)));
register("/app/channels", () => renderAppPage(async (me) => await renderChannels(me)));
register("/app/settings", () => renderAppPage(async (me) => await renderSettings(me)));
register("/admin", () => renderAdminPage(async (me) => await renderAdminDashboard(me)));
register("/admin/tenants", () => renderAdminPage(async (me) => await renderAdminTenants(me)));
register("/admin/users", () => renderAdminPage(async (me) => await renderAdminUsers(me)));

initRouter((path) => {
  if ((path === "/login" || path === "/signup") && getToken()) {
    void loadMe().then((me) => {
      navigate(me?.is_platform_admin ? "/admin" : "/app", true);
    });
    return true;
  }

  if (path.startsWith("/admin")) {
    if (!getToken()) {
      navigate("/login", true);
      return true;
    }
    if (path.startsWith("/admin/tenants/")) {
      const tenantId = path.replace("/admin/tenants/", "").split("/")[0];
      if (tenantId) {
        void renderAdminPage(async (me) => await renderAdminTenantDetail(me, tenantId));
        return true;
      }
    }
    void loadMe().then((me) => {
      if (me && !me.is_platform_admin) navigate("/app", true);
    });
  }

  const needsAuth = path.startsWith("/app") || path.startsWith("/admin");
  if (needsAuth && !getToken()) {
    navigate("/login", true);
    return true;
  }
  return false;
});

if (getPath() === "" || getPath() === "/index.html") {
  navigate("/", true);
}
