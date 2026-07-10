type Handler = () => void | Promise<void>;

const routes: Array<{ path: string; handler: Handler; auth?: boolean }> = [];
let routeGuard: ((path: string, needsAuth: boolean) => boolean) | null = null;

export function register(path: string, handler: Handler, auth = false) {
  routes.push({ path, handler, auth });
}

export function navigate(path: string, replace = false) {
  if (replace) history.replaceState(null, "", path);
  else history.pushState(null, "", path);
  void resolve();
}

export function getPath(): string {
  return window.location.pathname.replace(/\/$/, "") || "/";
}

export async function resolve() {
  const currentPath = getPath();
  const exact = routes.find((r) => r.path === currentPath);
  if (routeGuard?.(currentPath, exact?.auth || false)) return;

  if (!exact) {
    const fallback = routes.find((r) => r.path === "/");
    if (fallback && currentPath !== "/") {
      navigate("/", true);
      return;
    }
    return;
  }
  await exact.handler();
}

export function initRouter(onRoute: (path: string, needsAuth: boolean) => boolean) {
  routeGuard = onRoute;
  window.addEventListener("popstate", () => void resolve());
  void resolve();
}
