import { api } from "../api";
import type { TenantContext } from "../api/tenant-context";
import {
  metaChannelsAppConfigPath,
  metaChannelsConnectPagePath,
  metaChannelsDisconnectPath,
  metaChannelsPath,
  metaChannelsPendingPagesPath,
  metaChannelsSettingsPath,
  metaOAuthStartUrlPath,
  metaWhatsappExchangePath,
} from "../api/tenant-context";
import { renderAppLayout, type Me } from "../layouts/AppLayout";
import { el } from "../ui/helpers";
import { showToast } from "../ui/toast";

interface ChannelConnection {
  channel: string;
  status: string;
  display_name?: string | null;
  page_id?: string | null;
  ig_account_id?: string | null;
  phone_number_id?: string | null;
  webhook_subscribed?: boolean;
  last_event_at?: string | null;
  last_error?: string | null;
  token_expires_at?: string | null;
}

interface MetaChannelsResponse {
  connections: Record<string, ChannelConnection>;
  settings: {
    enabled: boolean;
    welcome_message: string;
    handoff_keywords: string[];
    max_reply_chars: number;
  };
  meta_config: {
    enabled: boolean;
    app_id: string | null;
    app_configured: boolean;
    app_secret_set: boolean;
    verify_token: string | null;
    fb_login_config_id: string | null;
    wa_embedded_signup_config_id: string | null;
    fb_sdk_version: string;
    webhook_callback_url: string;
    data_deletion_callback_url: string;
    oauth_redirect_uri: string;
  };
}

const SETUP_STEPS = [
  { title: "Create a Meta Business app at developers.facebook.com", doc: "https://developers.facebook.com/docs/development/create-an-app" },
  { title: "Save your App ID, App Secret, and config IDs below", doc: null },
  { title: "Paste webhook URL + verify token into Meta App Dashboard → Webhooks", doc: "https://developers.facebook.com/docs/graph-api/webhooks/getting-started/" },
  { title: "Instagram Professional account linked to a Facebook Page", doc: "https://developers.facebook.com/docs/messenger-platform/instagram/get-started/" },
  { title: "Connect Facebook & Instagram via OAuth", doc: null },
  { title: "Connect WhatsApp via Embedded Signup", doc: "https://developers.facebook.com/docs/whatsapp/embedded-signup/" },
];

const CHANNELS = [
  { id: "instagram", label: "Instagram", logo: "/assets/logos/instagram.svg" },
  { id: "messenger", label: "Messenger", logo: "/assets/logos/facebook.svg" },
  { id: "whatsapp", label: "WhatsApp", logo: "/assets/logos/whatsapp.svg" },
];

declare global {
  interface Window {
    FB?: {
      init: (opts: Record<string, unknown>) => void;
      login: (cb: (res: { authResponse?: { code?: string } }) => void, opts: Record<string, unknown>) => void;
    };
    fbAsyncInit?: () => void;
  }
}

export async function renderChannelsContent(me: Me, ctx?: TenantContext) {
  const content = el("div");
  if (!ctx?.tenantId) {
    content.append(el("h1", "page-title", "Channels"));
  }

  const data = await api(metaChannelsPath(ctx)) as MetaChannelsResponse;
  const header = el("div", "channels-header");
  header.append(
    el("p", "help-text", "Connect Instagram, Facebook Messenger, and WhatsApp to your RAG4All bot."),
  );

  const actions = el("div", "channels-actions");
  const fbBtn = el("button", "btn btn-primary", "Connect Facebook & Instagram");
  const waBtn = el("button", "btn btn-secondary", "Connect WhatsApp");
  actions.append(fbBtn, waBtn);
  header.appendChild(actions);
  content.appendChild(header);

  if (!data.meta_config.enabled) {
    content.append(
      el("div", "banner", "Meta channels are disabled on the server. Ask your platform admin to set META_CHANNELS_ENABLED=true."),
    );
  }

  content.appendChild(buildAppConfigPanel(data.meta_config, ctx));
  content.appendChild(buildSetupGuide());
  content.appendChild(buildChannelTiles(data.connections, ctx));
  content.appendChild(await buildSettingsPanel(data.settings, ctx));
  const docLink = el("p", "help-text");
  docLink.innerHTML = 'Full guide: see <code>docs/features/meta-channels.md</code> in the repository.';
  content.appendChild(docLink);

  const configured = data.meta_config.app_configured;
  if (!configured) {
    fbBtn.disabled = true;
    fbBtn.title = "Save your Meta App ID and App Secret first";
    waBtn.disabled = true;
    waBtn.title = "Save your Meta App ID and App Secret first";
  } else {
    fbBtn.onclick = async () => {
      try {
        const { url } = await api(metaOAuthStartUrlPath(ctx)) as { url: string };
        window.location.href = url;
      } catch (e) {
        showToast((e as Error).message, "error");
      }
    };

    const waConfigId = data.meta_config.wa_embedded_signup_config_id;
    const appId = data.meta_config.app_id;
    if (!waConfigId || !appId) {
      waBtn.disabled = true;
      waBtn.title = "Add WhatsApp Embedded Signup config ID in Meta app settings";
    } else {
      waBtn.onclick = () => launchWhatsAppSignup(appId, waConfigId, data.meta_config.fb_sdk_version, ctx);
    }
  }

  handleOAuthReturn(ctx);
  return content;
}

function buildAppConfigPanel(
  meta: MetaChannelsResponse["meta_config"],
  ctx?: TenantContext,
): HTMLElement {
  const panel = el("div", "card channels-app-config");
  panel.append(
    el("h2", "", "Your Meta app"),
    el("p", "help-text", "Minimum for Instagram & Messenger: App ID + App Secret only. Copy the three URLs into your Meta app dashboard after saving."),
  );

  const required = el("p", "help-text channels-field-hint", "Required");
  const optional = el("p", "help-text channels-field-hint", "Optional");

  const appId = el("input", "input") as HTMLInputElement;
  appId.value = meta.app_id || "";
  appId.placeholder = "Numeric App ID from Meta Dashboard → Settings → Basic";
  const appSecret = el("input", "input") as HTMLInputElement;
  appSecret.type = "password";
  appSecret.placeholder = meta.app_secret_set ? "Leave blank to keep existing secret" : "App Secret";
  const verifyToken = el("input", "input") as HTMLInputElement;
  verifyToken.value = meta.verify_token || "";
  verifyToken.placeholder = "Auto-generated on save if empty";
  const fbConfig = el("input", "input") as HTMLInputElement;
  fbConfig.value = meta.fb_login_config_id || "";
  fbConfig.placeholder = "Facebook Login for Business config ID";
  const waConfig = el("input", "input") as HTMLInputElement;
  waConfig.value = meta.wa_embedded_signup_config_id || "";
  waConfig.placeholder = "WhatsApp Embedded Signup config ID";

  const urls = el("div", "channels-meta-urls");
  urls.append(
    copyRow("Webhook callback URL", meta.webhook_callback_url),
    copyRow("OAuth redirect URI", meta.oauth_redirect_uri),
    copyRow("Data deletion URL", meta.data_deletion_callback_url),
  );

  const save = el("button", "btn btn-primary", "Save Meta app settings");
  save.onclick = async () => {
    const body: Record<string, string> = {};
    if (appId.value.trim()) body.app_id = appId.value.trim();
    if (appSecret.value.trim()) body.app_secret = appSecret.value.trim();
    if (verifyToken.value.trim()) body.verify_token = verifyToken.value.trim();
    if (fbConfig.value.trim()) body.fb_login_config_id = fbConfig.value.trim();
    if (waConfig.value.trim()) body.wa_embedded_signup_config_id = waConfig.value.trim();
    if (!appId.value.trim() && !meta.app_id) {
      showToast("App ID is required", "error");
      return;
    }
    if (!meta.app_secret_set && !body.app_secret) {
      showToast("App Secret is required", "error");
      return;
    }
    try {
      const res = await api(metaChannelsAppConfigPath(ctx), {
        method: "PUT",
        body: JSON.stringify(body),
      }) as { meta_config: MetaChannelsResponse["meta_config"] };
      if (res.meta_config.verify_token) verifyToken.value = res.meta_config.verify_token;
      showToast("Meta app settings saved");
      window.location.reload();
    } catch (e) {
      showToast((e as Error).message, "error");
    }
  };

  panel.append(
    required.cloneNode(true) as HTMLElement,
    field("App ID", appId),
    field("App Secret", appSecret),
    el("p", "help-text", "Verify token is auto-generated — copy it and the webhook URL into Meta → Webhooks."),
    field("Webhook verify token", verifyToken),
    optional.cloneNode(true) as HTMLElement,
    field("FB Login config ID (skip for local dev — uses scopes instead)", fbConfig),
    field("WhatsApp Embedded Signup config ID (WhatsApp only)", waConfig),
    el("p", "help-text", "Paste these into Meta App Dashboard (read-only):"),
    urls,
    save,
  );
  return panel;
}

function copyRow(label: string, value: string): HTMLElement {
  const row = el("div", "channels-copy-row");
  const input = el("input", "input") as HTMLInputElement;
  input.value = value;
  input.readOnly = true;
  const copy = el("button", "btn btn-ghost btn-sm", "Copy");
  copy.onclick = () => {
    void navigator.clipboard.writeText(value);
    showToast("Copied");
  };
  row.append(el("label", "", label), input, copy);
  return row;
}

export async function renderChannels(me: Me) {
  const content = await renderChannelsContent(me);
  return renderAppLayout(me, content, "/app/channels");
}

export function buildChannelsPanel(container: HTMLElement, me: Me, ctx?: TenantContext) {
  void renderChannelsContent(me, ctx).then((panel) => {
    container.innerHTML = "";
    container.appendChild(panel);
  });
}

function buildSetupGuide(): HTMLElement {
  const section = el("div", "card channels-setup");
  section.append(el("h2", "", "Setup checklist"));
  const list = el("ol", "channels-setup-list");
  SETUP_STEPS.forEach((step, i) => {
    const li = el("li", "channels-setup-step");
    li.append(el("span", "channels-setup-num", String(i + 1)), el("span", "", step.title));
    if (step.doc) {
      const link = el("a", "channels-setup-link", "Docs") as HTMLAnchorElement;
      link.href = step.doc;
      link.target = "_blank";
      link.rel = "noopener";
      li.appendChild(link);
    }
    list.appendChild(li);
  });
  section.appendChild(list);
  return section;
}

function buildChannelTiles(
  connections: Record<string, ChannelConnection>,
  ctx?: TenantContext,
): HTMLElement {
  const grid = el("div", "health-grid channels-grid");
  CHANNELS.forEach((ch) => {
    const conn = connections[ch.id];
    const tile = el("div", "health-tile channels-tile");
    const logo = el("img", "channels-tile-logo") as HTMLImageElement;
    logo.src = ch.logo;
    logo.alt = "";
    const status = conn?.status || "disconnected";
    const badgeClass = status === "connected" ? "ok" : status === "error" ? "fail" : "pending";
    tile.append(
      logo,
      el("strong", "", ch.label),
      el("span", `badge ${badgeClass}`, status),
    );
    if (conn?.display_name) tile.append(el("p", "help-text", conn.display_name));
    if (conn?.last_error) tile.append(el("p", "help-text channels-error", conn.last_error));
    if (conn?.webhook_subscribed) tile.append(el("span", "badge ok", "Webhooks"));
    if (status === "connected") {
      const disc = el("button", "btn btn-ghost btn-sm", "Disconnect");
      disc.onclick = async () => {
        try {
          await api(metaChannelsDisconnectPath(ctx), {
            method: "POST",
            body: JSON.stringify({ channel: ch.id }),
          });
          showToast("Disconnected");
          window.location.reload();
        } catch (e) {
          showToast((e as Error).message, "error");
        }
      };
      tile.appendChild(disc);
    }
    grid.appendChild(tile);
  });
  return grid;
}

async function buildSettingsPanel(
  settings: MetaChannelsResponse["settings"],
  ctx?: TenantContext,
): Promise<HTMLElement> {
  const panel = el("div", "card channels-settings");
  panel.append(el("h2", "", "Bot settings"));

  const enabled = el("input") as HTMLInputElement;
  enabled.type = "checkbox";
  enabled.checked = settings.enabled;
  const welcome = el("input", "input") as HTMLInputElement;
  welcome.value = settings.welcome_message || "";
  welcome.placeholder = "Optional welcome prefix for first reply";
  const handoff = el("input", "input") as HTMLInputElement;
  handoff.value = (settings.handoff_keywords || []).join(", ");
  const maxChars = el("input", "input") as HTMLInputElement;
  maxChars.type = "number";
  maxChars.value = String(settings.max_reply_chars || 900);

  const save = el("button", "btn btn-primary", "Save settings");
  save.onclick = async () => {
    try {
      await api(metaChannelsSettingsPath(ctx), {
        method: "PUT",
        body: JSON.stringify({
          enabled: enabled.checked,
          welcome_message: welcome.value,
          handoff_keywords: handoff.value.split(",").map((s) => s.trim()).filter(Boolean),
          max_reply_chars: Number(maxChars.value) || 900,
        }),
      });
      showToast("Saved");
    } catch (e) {
      showToast((e as Error).message, "error");
    }
  };

  panel.append(
    field("Auto-reply enabled", enabled),
    field("Welcome message (optional)", welcome),
    field("Handoff keywords (comma-separated)", handoff),
    field("Max reply characters", maxChars),
    save,
  );
  return panel;
}

function field(label: string, input: HTMLElement) {
  const f = el("div", "field");
  f.append(el("label", "", label), input);
  return f;
}

function handleOAuthReturn(ctx?: TenantContext) {
  const params = new URLSearchParams(window.location.search);
  if (params.get("meta_connected")) {
    showToast("Facebook & Instagram connected");
    window.history.replaceState({}, "", "/app/channels");
  }
  if (params.get("meta_error")) {
    showToast(`Connection failed: ${params.get("meta_error")}`, "error");
    window.history.replaceState({}, "", "/app/channels");
  }
  if (params.get("meta_pick_page")) {
    void showPagePicker(ctx);
    window.history.replaceState({}, "", "/app/channels");
  }
}

async function showPagePicker(ctx?: TenantContext) {
  try {
    const pending = await api(metaChannelsPendingPagesPath(ctx)) as {
      pages: Array<{ id: string; name: string; ig_account_id?: string | null }>;
    };
    if (!pending.pages?.length) return;
    const pick = window.prompt(
      `Select a Facebook Page ID:\n${pending.pages.map((p) => `${p.name} (${p.id})`).join("\n")}`,
      pending.pages[0].id,
    );
    if (!pick) return;
    await api(metaChannelsConnectPagePath(ctx), {
      method: "POST",
      body: JSON.stringify({ page_id: pick }),
    });
    showToast("Page connected");
    window.location.reload();
  } catch (e) {
    showToast((e as Error).message, "error");
  }
}

function loadFbSdk(appId: string, version: string): Promise<void> {
  return new Promise((resolve) => {
    if (window.FB) {
      resolve();
      return;
    }
    window.fbAsyncInit = () => {
      window.FB?.init({ appId, cookie: true, xfbml: false, version });
      resolve();
    };
    if (!document.getElementById("facebook-jssdk")) {
      const script = document.createElement("script");
      script.id = "facebook-jssdk";
      script.async = true;
      script.defer = true;
      script.src = "https://connect.facebook.net/en_US/sdk.js";
      document.body.appendChild(script);
    }
  });
}

async function launchWhatsAppSignup(
  appId: string,
  configId: string,
  sdkVersion: string,
  ctx?: TenantContext,
) {
  let wabaId = "";
  let phoneNumberId = "";
  let displayPhone = "";

  const onMessage = (event: MessageEvent) => {
    if (!event.origin.endsWith("facebook.com")) return;
    try {
      const data = typeof event.data === "string" ? JSON.parse(event.data) : event.data;
      if (data?.type === "WA_EMBEDDED_SIGNUP") {
        wabaId = data.data?.waba_id || wabaId;
        phoneNumberId = data.data?.phone_number_id || phoneNumberId;
        displayPhone = data.data?.display_phone_number || displayPhone;
      }
    } catch {
      /* ignore */
    }
  };
  window.addEventListener("message", onMessage);

  await loadFbSdk(appId, sdkVersion);
  window.FB?.login(
    async (response) => {
      window.removeEventListener("message", onMessage);
      const code = response.authResponse?.code;
      if (!code) {
        showToast("WhatsApp signup cancelled", "error");
        return;
      }
      try {
        await api(metaWhatsappExchangePath(), {
          method: "POST",
          body: JSON.stringify({
            code,
            waba_id: wabaId || undefined,
            phone_number_id: phoneNumberId || undefined,
            display_phone_number: displayPhone || undefined,
          }),
        });
        showToast("WhatsApp connected");
        window.location.reload();
      } catch (e) {
        showToast((e as Error).message, "error");
      }
    },
    {
      config_id: configId,
      response_type: "code",
      override_default_response_type: true,
    },
  );
}
