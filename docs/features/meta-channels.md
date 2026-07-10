# Meta Channels (Instagram, Messenger, WhatsApp)

Connect **Instagram DMs**, **Facebook Messenger**, and **WhatsApp** to the same RAG4All bot used by your website widget.

Official references:
- [Instagram Messaging Webhooks](https://developers.facebook.com/docs/messenger-platform/instagram/features/webhook/)
- [Messenger Webhooks](https://developers.facebook.com/docs/messenger-platform/webhooks/)
- [WhatsApp Cloud API Webhooks](https://developers.facebook.com/docs/whatsapp/cloud-api/guides/set-up-webhooks/)
- [Facebook Login for Business](https://developers.facebook.com/docs/facebook-login/facebook-login-for-business/)
- [WhatsApp Embedded Signup](https://developers.facebook.com/docs/whatsapp/embedded-signup/)

## Platform operator (env)

Enable the feature for all tenants:

```env
META_CHANNELS_ENABLED=true
API_PUBLIC_URL=https://your-api.example   # public HTTPS URL for webhooks/OAuth
META_GRAPH_VERSION=v25.0
META_FB_SDK_VERSION=v25.0
META_OAUTH_REDIRECT_URI=                  # optional override; default is {API_PUBLIC_URL}/v1/meta/oauth/callback
```

`META_APP_ID`, `META_APP_SECRET`, and `META_VERIFY_TOKEN` are **optional** server defaults. Each tenant configures their own Meta app in **Channels → Your Meta app**.

## Tenant setup

### 1. Configure your Meta app in RAG4All

1. Create a **Business** type app at [developers.facebook.com](https://developers.facebook.com)
2. In RAG4All → **Channels** → **Your Meta app**, save:
   - App ID and App Secret
   - Webhook verify token (auto-generated if empty — paste into Meta Dashboard)
   - Facebook Login for Business config ID (Instagram/Messenger)
   - WhatsApp Embedded Signup config ID (optional until WhatsApp)
3. Copy the displayed **Webhook callback URL**, **OAuth redirect URI**, and **Data deletion URL** into your Meta App Dashboard

### Instagram + Messenger (one button)

1. Instagram account must be **Professional** (Business/Creator) linked to a Facebook Page
2. Enable **Allow access to messages** in Instagram message controls
3. In RAG4All → **Channels**, click **Connect Facebook & Instagram**
4. Select your Facebook Page (enables Messenger; Instagram if linked)
5. Send a test DM from an account with an **app role** until App Review is approved

### WhatsApp (separate button)

1. Complete platform Tech Provider requirements (see above)
2. Click **Connect WhatsApp** (Embedded Signup v4 via Facebook JS SDK)
3. Complete Meta's signup flow (WABA + phone number)
4. Add payment method to WABA in Meta Business Suite
5. Send a test WhatsApp message

## How it works

```
Meta webhook → POST /v1/webhooks/meta
  → HMAC verify (X-Hub-Signature-256)
  → branch on object: instagram | page | whatsapp_business_account
  → resolve tenant by ig_account_id / page_id / phone_number_id
  → ChatOrchestrator (same RAG/Text2SQL brain)
  → reply via Graph API (PAGE_ID/messages or PHONE_NUMBER_ID/messages)
```

## Bot settings

In **Channels** → **Bot settings**:

- **Auto-reply enabled** — master toggle
- **Handoff keywords** — stop bot when user asks for human (default: human, agent, representative)
- **Max reply characters** — truncate long answers (Instagram max 1000 bytes UTF-8)

## WhatsApp 24-hour window

Free-form replies only work within the **customer service window** (24h after user's last message). Outside the window, use pre-approved **template messages** (not yet automated in v1).

## Local development

Use [ngrok](https://ngrok.com) or similar for HTTPS webhook URL:

```bash
ngrok http 8000
```

Set callback URL to `https://YOUR-NGROK/v1/webhooks/meta` in Meta App Dashboard.

## Troubleshooting

| Issue | Fix |
|-------|-----|
| No webhooks received | App must be **published**; user must be app tester until App Review |
| Instagram DMs not arriving | Enable "Allow access to messages"; verify Page subscribed to `messages` |
| `#200 pages_messaging` on subscribe | Request `pages_messaging` permission |
| WhatsApp connect disabled | Set `META_WA_EMBEDDED_SIGNUP_CONFIG_ID`; complete Tech Provider |
| Duplicate replies | Built-in Redis dedup by message ID (5 min TTL) |

## API endpoints

| Method | Path | Purpose |
|--------|------|---------|
| GET/POST | `/v1/webhooks/meta` | Unified Meta webhook |
| PUT | `/v1/dashboard/meta-channels/app-config` | Save tenant Meta app credentials |
| GET | `/v1/dashboard/meta-channels/oauth-start-url` | Get Facebook/IG OAuth URL (authenticated) |
| GET | `/v1/meta/oauth/start` | Legacy redirect to Facebook/IG OAuth |
| GET | `/v1/meta/oauth/callback` | OAuth callback |
| POST | `/v1/meta/whatsapp/exchange` | Exchange Embedded Signup code |
| POST | `/v1/meta/data-deletion` | Meta data deletion callback |
| GET | `/v1/dashboard/meta-channels` | List connections |
| PUT | `/v1/dashboard/meta-channels/settings` | Bot toggles |
