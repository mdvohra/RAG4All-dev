import { api } from "../api";
import type { TenantContext } from "../api/tenant-context";
import { llmTestPath, settingsPath } from "../api/tenant-context";
import { buildChannelsPanel } from "./channels";
import { buildDatabaseForm } from "./database";
import { PROVIDER_MODELS } from "../config";
import { renderAppLayout, type Me } from "../layouts/AppLayout";
import { el, normalizeUrl } from "../ui/helpers";
import { showToast } from "../ui/toast";

export async function renderSettingsContent(me: Me, ctx?: TenantContext) {
  const settings = await api(settingsPath(ctx)) as Record<string, unknown>;
  const content = el("div");
  if (!ctx?.tenantId) {
    content.append(el("h1", "page-title", "Settings"));
  }

  const tabs = el("div", "tabs");
  const panels: Record<string, HTMLElement> = {};
  let active = "website";

  ["website", "ai", "database", "channels", "widget"].forEach((tabId) => {
    const labels: Record<string, string> = {
      website: "Website",
      ai: "AI",
      database: "Database",
      channels: "Channels",
      widget: "Widget",
    };
    const tab = el("button", `tab${active === tabId ? " active" : ""}`, labels[tabId]);
    tab.onclick = () => {
      active = tabId;
      tabs.querySelectorAll(".tab").forEach((t, i) => {
        const ids = ["website", "ai", "database", "channels", "widget"];
        t.className = `tab${ids[i] === tabId ? " active" : ""}`;
      });
      panelHost.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
      panels[tabId].classList.remove("hidden");
    };
    tabs.appendChild(tab);
    panels[tabId] = el("div", `tab-panel card${tabId !== active ? " hidden" : ""}`);
  });

  const siteInput = el("input", "input") as HTMLInputElement;
  siteInput.value = (settings.site_url as string) || "";
  panels.website.append(
    el("h2", "", "Website"),
    el("p", "help-text", "Used to verify widget requests from your domain."),
    field("Site URL", siteInput),
    saveButton(settingsPath(ctx), () => ({ site_url: normalizeUrl(siteInput.value) })),
  );

  const providerSelect = el("select", "input") as HTMLSelectElement;
  ["openai", "anthropic", "gemini", "ollama", "custom"].forEach((p) => {
    const opt = el("option") as HTMLOptionElement;
    opt.value = p;
    opt.textContent = p;
    if (settings.llm_provider === p) opt.selected = true;
    providerSelect.appendChild(opt);
  });
  const keyInput = el("input", "input") as HTMLInputElement;
  keyInput.type = "password";
  keyInput.placeholder = "Leave blank to keep existing key";
  const modelInput = el("input", "input") as HTMLInputElement;
  modelInput.value = (settings.llm_model as string) || "";
  const baseInput = el("input", "input") as HTMLInputElement;
  baseInput.value = (settings.llm_base_url as string) || "";
  const testResult = el("div");

  const aiSave = el("button", "btn btn-primary", "Save");
  aiSave.onclick = async () => {
    const body: Record<string, string> = {
      llm_provider: providerSelect.value,
      llm_model: modelInput.value || PROVIDER_MODELS[providerSelect.value],
    };
    if (keyInput.value.trim()) body.llm_api_key = keyInput.value.trim();
    if (baseInput.value.trim()) body.llm_base_url = baseInput.value.trim();
    if (providerSelect.value === "openai") {
      body.embedding_provider = "openai";
      body.embedding_model = "text-embedding-3-small";
    }
    try {
      await api(settingsPath(ctx), { method: "PUT", body: JSON.stringify(body) });
      showToast("Saved");
    } catch (e) {
      showToast((e as Error).message, "error");
    }
  };

  const aiTest = el("button", "btn btn-secondary", "Test connection");
  aiTest.style.marginLeft = "8px";
  aiTest.onclick = async () => {
    aiTest.disabled = true;
    try {
      const d = await api(llmTestPath(ctx), {
        method: "POST",
        body: JSON.stringify({
          provider: providerSelect.value,
          api_key: keyInput.value.trim() || null,
          model: modelInput.value || PROVIDER_MODELS[providerSelect.value],
          base_url: baseInput.value.trim() || null,
        }),
      }) as { ok: boolean; content?: string; error?: string };
      testResult.innerHTML = d.ok
        ? `<span class="badge ok">OK</span> ${d.content || ""}`
        : `<span class="badge fail">Failed</span> ${d.error || ""}`;
    } catch (e) {
      showToast((e as Error).message, "error");
    }
    aiTest.disabled = false;
  };

  panels.ai.append(
    el("h2", "", "AI provider"),
    el("p", "help-text", "Bring your own API key. Keys are encrypted at rest."),
    field("Provider", providerSelect),
    field("API key", keyInput),
    field("Model", modelInput),
    field("Base URL (custom)", baseInput),
    aiSave,
    aiTest,
    testResult,
  );

  panels.database.append(el("h2", "", "Database connection"), el("p", "help-text", "Optional: connect a read-only database for Text-to-SQL queries."));
  buildDatabaseForm(panels.database, { compact: true, ctx });

  panels.channels.append(el("h2", "", "Social channels"), el("p", "help-text", "Instagram, Messenger, and WhatsApp auto-responder."));
  buildChannelsPanel(panels.channels, me, ctx);

  const titleInput = el("input", "input") as HTMLInputElement;
  titleInput.value = (settings.widget_title as string) || "";
  const welcomeInput = el("input", "input") as HTMLInputElement;
  welcomeInput.value = (settings.welcome_message as string) || "";
  const colorInput = el("input", "input") as HTMLInputElement;
  colorInput.type = "color";
  colorInput.value = (settings.widget_primary_color as string) || "#5B4FE8";
  const startersInput = el("textarea", "input") as HTMLTextAreaElement;
  startersInput.rows = 4;
  const starters = (settings.starter_questions as string[]) || [];
  startersInput.value = starters.join("\n");

  panels.widget.append(
    el("h2", "", "Widget appearance"),
    field("Title", titleInput),
    el("p", "help-text", "Shown in the chat panel header."),
    field("Welcome message", welcomeInput),
    field("Primary color", colorInput),
    field("Starter questions (one per line)", startersInput),
    saveButton(settingsPath(ctx), () => ({
      widget_title: titleInput.value,
      welcome_message: welcomeInput.value,
      widget_primary_color: colorInput.value,
      starter_questions: startersInput.value.split("\n").map((s) => s.trim()).filter(Boolean),
    })),
    el("p", "help-text", `Widget key: ${me.widget_key}`),
  );

  const panelHost = el("div");
  Object.values(panels).forEach((p) => panelHost.appendChild(p));
  content.append(tabs, panelHost);
  return content;
}

export async function renderSettings(me: Me) {
  const content = await renderSettingsContent(me);
  return renderAppLayout(me, content, "/app/settings");
}

function field(label: string, input: HTMLElement) {
  const f = el("div", "field");
  f.append(el("label", "", label), input);
  return f;
}

function saveButton(path: string, getBody: () => Record<string, unknown>) {
  const b = el("button", "btn btn-primary", "Save");
  b.onclick = async () => {
    try {
      await api(path, { method: "PUT", body: JSON.stringify(getBody()) });
      showToast("Saved");
    } catch (e) {
      showToast((e as Error).message, "error");
    }
  };
  return b;
}
