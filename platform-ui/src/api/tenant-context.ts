export interface TenantContext {
  tenantId?: string;
}

export function platformTenantPath(tenantId: string, suffix: string): string {
  const path = suffix.startsWith("/") ? suffix : `/${suffix}`;
  return `/platform/tenants/${tenantId}${path}`;
}

export function settingsPath(ctx?: TenantContext): string {
  if (ctx?.tenantId) return platformTenantPath(ctx.tenantId, "/settings");
  return "/dashboard/settings";
}

export function dataSourcesPath(ctx?: TenantContext): string {
  if (ctx?.tenantId) return platformTenantPath(ctx.tenantId, "/data-sources");
  return "/data-sources";
}

export function collectionsPath(ctx?: TenantContext): string {
  if (ctx?.tenantId) return platformTenantPath(ctx.tenantId, "/collections");
  return "/collections";
}

export function documentsPath(ctx: TenantContext, collectionId: string): string {
  if (ctx.tenantId) return platformTenantPath(ctx.tenantId, `/collections/${collectionId}/documents`);
  return `/collections/${collectionId}/documents`;
}

export function documentDeletePath(ctx: TenantContext, documentId: string): string {
  if (ctx.tenantId) return platformTenantPath(ctx.tenantId, `/documents/${documentId}`);
  return `/documents/${documentId}`;
}

export function llmTestPath(ctx?: TenantContext): string {
  if (ctx?.tenantId) return platformTenantPath(ctx.tenantId, "/settings/llm/test");
  return "/dashboard/settings/llm/test";
}

export function dataSourcesTestPath(ctx?: TenantContext): string {
  if (ctx?.tenantId) return platformTenantPath(ctx.tenantId, "/data-sources/test");
  return "/data-sources/test";
}

export function dataSourcesSyncPath(ctx?: TenantContext): string {
  if (ctx?.tenantId) return platformTenantPath(ctx.tenantId, "/data-sources/sync");
  return "/data-sources/sync";
}

export function metaChannelsPath(ctx?: TenantContext): string {
  if (ctx?.tenantId) return platformTenantPath(ctx.tenantId, "/meta-channels");
  return "/dashboard/meta-channels";
}

export function metaChannelsSettingsPath(ctx?: TenantContext): string {
  return `${metaChannelsPath(ctx)}/settings`;
}

export function metaChannelsPendingPagesPath(ctx?: TenantContext): string {
  return `${metaChannelsPath(ctx)}/pending-pages`;
}

export function metaChannelsConnectPagePath(ctx?: TenantContext): string {
  return `${metaChannelsPath(ctx)}/connect-page`;
}

export function metaChannelsDisconnectPath(ctx?: TenantContext): string {
  return `${metaChannelsPath(ctx)}/disconnect`;
}

export function metaChannelsAppConfigPath(ctx?: TenantContext): string {
  return `${metaChannelsPath(ctx)}/app-config`;
}

export function metaOAuthStartUrlPath(ctx?: TenantContext): string {
  if (ctx?.tenantId) return platformTenantPath(ctx.tenantId, "/meta-channels/oauth-start-url");
  return "/dashboard/meta-channels/oauth-start-url";
}

export function metaWhatsappExchangePath(): string {
  return "/meta/whatsapp/exchange";
}
