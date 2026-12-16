# Social media manager and client integrations

Open **Social planner** for the content calendar and **Clients & channels** for client accounts, API deliveries, conversations, and website reports.

## Implemented

- Separate internal client workspaces, required ERPNext Customer links, company scope, explicit project links, and named team members. Projects Manager members manage clients and connections; other member staff can handle conversations. System Managers can administer all clients within accessible companies. Project and post permissions are rechecked before publishing.
- Meta Facebook Login authorization for Facebook Pages and Page-linked Instagram professional accounts; Google OAuth for Business Profile locations and website analytics; TikTok Login Kit. Authorizations bind to the client, logged-in user, session, and a ten-minute single-use state. Google and TikTok use PKCE. Tokens are encrypted Frappe Password fields and never returned by the API.
- Account discovery, explicit resource selection, access checks, status/errors, token refresh for Google/TikTok, and local disconnect. A resource can have only one enabled client binding; disconnect before moving or reconnecting it. Disconnect removes encrypted tokens and cancels queued deliveries; provider consent is revoked separately in provider account settings. Existing provider posts/messages remain.
- WhatsApp Cloud API onboarding using an authorized system-user token, WABA ID, and phone number ID. The server checks the number's WABA membership and subscribes the app. Embedded Signup is not implemented in this release.
- API delivery queue: Facebook text/single-photo posts, Instagram single-image posts, Google Business standard local posts, and TikTok video draft uploads. Media URLs must be HTTPS and use an administrator-allowlisted hostname. TikTok URL ownership must also be verified with TikTok. No file-upload or video-transcoding service is included.
- TikTok draft uploads become **Awaiting creator**, not Published. The creator opens the TikTok inbox notification and finishes publishing. Captions are retained locally for reference and are not transferred by the draft-upload API. Check creator completion polls the provider after the creator acts. Direct Post is an explicit administrator option, disabled by default, requiring eligible provider approval. This internal agency workspace is not certified for TikTok Direct Post audit eligibility.
- Signed Meta webhook ingestion for incoming Facebook, Instagram, and WhatsApp messages, duplicate suppression, client/number/account routing, staff assignment, and Open/Resolved conversation state. Text replies respect a 24-hour window. WhatsApp also supports approved text-only templates without variables, media, or buttons. Only WhatsApp delivery/read receipts are tracked. Historical chats and comment threads are not imported; unsupported attachments are shown as a note to view in the provider inbox.
- Google Business imports the latest 50 reviews and updates locally imported reviews on repeat imports; staff can publish/update review replies. This is not a historical review backfill or live notifications integration.
- GA4 active users, sessions, and page views, plus Search Console clicks, impressions, CTR, and position for the previous 28 days. The selected property/site is authoritative; the client's website URL is a reference link, not proof of ownership. Facebook, Instagram, TikTok, and Google Business engagement dashboards are not implemented; access checks show account/capability diagnostics.
- Existing calendar/workflow/agenda, filters, saved editorial posts, and CSV export remain available. Google Business is now a content platform option.

## Install and configure

Deploy the code and rebuilt frontend assets to a **staging Frappe/ERPNext 16 site**. Run normal site migration and restart web/worker processes. Six internal DocTypes are added; generic REST access is disabled for them. ESAFE Social Provider is administrator-only configuration. No live bench or provider account was available in the local Windows workspace.

1. Ensure the site's canonical URL uses HTTPS. Enable the scheduler and `long` queue worker. The social dispatcher runs every minute and takes up to 100 due records per pass. Scheduled timestamps and inbox timestamps are UTC; actual provider availability and worker timing can delay publishing.
2. As System Manager, open **ESAFE Social Provider** (`/app/esafe-social-provider`). Create one enabled row each for Meta, TikTok, and Google, supplying the developer app ID/client ID and encrypted client secret. Never store secrets in source, frontend environment variables, captions, or chat.
3. Meta: set a supported Graph API version (initial default `v27.0`) and a strong webhook verification token. Enable Facebook Login and the relevant Pages/Instagram/WhatsApp products. Obtain the app review/advanced access and business verification required for client accounts. The Instagram flow uses a professional account linked to a Facebook Page. Subscribe the app's webhook to Page/Instagram messaging and WhatsApp `messages`; selected Pages are subscribed during account binding.
4. Google: enable Business Profile Account Management/Business Information/My Business APIs, Analytics Admin/Data APIs, and Search Console API as needed. Configure the consent screen, test users or production verification, and Web application OAuth credentials. Business Profile API access approval is separate. This connector does not reuse or modify personal Google Calendar credentials.
5. TikTok: configure Login Kit, the `user.info.basic`, `video.list`, and `video.upload` scopes and Content Posting upload access. Register the callback and verify media-domain ownership. Leave Direct Post disabled for draft upload. If an eligible app has approved `video.publish` access, the Direct Post option can be enabled for development validation; full audit UX certification remains a separate rollout requirement.
6. Add the direct media hostnames in **Media Domains**, comma-separated and without schemes. Folder/Drive links are not publishable media. TikTok requires its own domain verification in addition to this allowlist.
7. Register this exact OAuth callback using the actual site origin:

   `https://YOUR-SITE/api/method/esafe_project_manager.social.oauth_callback`

   Register the Meta webhook:

   `https://YOUR-SITE/api/method/esafe_project_manager.social.meta_webhook`

   Setup displays the installation's exact callback URLs. Webhook GET verification returns a plain challenge; POST requests require the raw-body Meta HMAC signature. Do not disable site CSRF validation.
8. Add a client, company, required ERPNext Customer, internal team, and linked projects. Only projects belonging to that company and Customer can be linked. An existing Customer association cannot be changed; use a separate workspace for another Customer. Previously unlinked workspaces remain visible for repair, but channel actions require a Customer link. Connect a channel, choose **Find accounts**, select its account/location/property, then **Check access**. Use separate authorizations to add multiple assets. WhatsApp uses the separate credential form and does not save credentials in preview.

## Publishing behavior and recovery

Mark a saved post **Ready**, ensure its project belongs to the client, and use **Publishing → Schedule API post**. Select a matching account and future UTC time. The API snapshots the caption/media/options and rechecks the actor's permissions and current content before sending. Editing content or workflow after scheduling stops dispatch for review. An editorial Scheduled status alone does not enqueue API delivery. The delivery ledger records actual API outcomes; it does not change editorial post status automatically.

Request keys and connection/post checks prevent duplicate queue entries. Writes are committed as Sending before contacting providers. An interrupted or ambiguous write remains Sending/Needs review and is never blindly retried. Check the provider and use **Record verified live post** when a live post exists. Reconciliation records the acting user. A failed preflight can be corrected and queued with a new request key. There is no automatic retry of uncertain network writes and no exactly-once guarantee across remote APIs and the local database. Queued deliveries can be cancelled; sending/processing deliveries must finish or be reviewed before disconnect.

Inbox sends also persist a request key before the provider call. Accepted means provider acceptance, not recipient delivery. A timeout becomes Needs review; inspect the provider before sending another message. WhatsApp template sending is limited to existing imported conversations; broadcast campaigns and opt-in collection are not included. Instagram replies are limited to 1000 UTF-8 bytes, Facebook to 2000 characters, and WhatsApp to 4096 characters.

## API surface

All methods use `/api/method/esafe_project_manager.social.METHOD`. Session authentication or normal Frappe API authentication is required except for the signed Meta webhook; browser POST mutations use Frappe CSRF. The server determines the acting user. Client-supplied user IDs never grant access.

| Method | HTTP | Purpose |
| --- | --- | --- |
| `clients`, `workspace` | GET | Accessible clients and client-scoped connection/delivery/thread metadata |
| `save_client` | POST | Create/update a workspace with optimistic revision checking |
| `connect`, `oauth_callback` | POST / GET | Begin and complete provider OAuth |
| `discover`, `select_resource`, `check_connection`, `disconnect` | POST | Manage a client's selected account binding |
| `connect_whatsapp` | POST | Check and encrypt administrator-provided Cloud API credentials |
| `schedule_post`, `cancel_delivery`, `resolve_delivery`, `refresh_delivery` | POST | Queue, cancel, reconcile, or check creator completion |
| `thread_messages`, `templates` | GET | Client-scoped conversation history and approved WhatsApp templates |
| `update_thread`, `reply`, `sync_reviews` | POST | Assign/resolve conversations, send replies, and import Google reviews |
| `meta_webhook` | GET / POST | Plain verification challenge and signed provider event ingestion |

List limits: 500 clients/connections, latest 100 deliveries/conversations, first 200 messages per conversation, latest 50 Google reviews, and first 100 WhatsApp templates. Full pagination/backfills and client-facing logins are not part of this version.

## Validation and rollout

Local automated tests mock Frappe/provider HTTP; they cover membership isolation, cross-client post rejection, session-bound OAuth, secret-safe responses, media restrictions, raw-body signatures, duplicate inbound events, reply windows, request idempotency, changed-post preflight, uncertain publishing, and TikTok draft states. They do not certify real OAuth, encryption/database behavior, provider permissions, or webhook delivery. Preview tests confirm no provider credentials are saved and no fake connections/metrics/messages are shown. Browser checks cover client creation, project selection, setup, and desktop/mobile empty states.

Before enabling client accounts on staging, verify OAuth cancellation/replay/wrong session, resource discovery and multiple clients, token expiry/revocation, generic REST denial, field encryption and disconnect cleanup, worker restarts at the Sending boundary, duplicate webhooks, permission revocation, provider-specific test publishing, creator completion, incoming/reply receipts, review updates, and known GA4/Search Console totals. Enable production use only after those live checks pass.

References: [Meta Page publishing](https://developers.facebook.com/docs/graph-api/reference/page/feed/), [Instagram messaging](https://developers.facebook.com/documentation/business-messaging/instagram-messaging/features/send-message), [WhatsApp platform](https://developers.facebook.com/documentation/business-messaging/whatsapp/overview), [TikTok upload](https://developers.tiktok.com/docs/en/content-posting-api-reference-upload-video), [TikTok sharing requirements](https://developers.tiktok.com/docs/en/content-sharing-guidelines), [Google Business prerequisites](https://developers.google.com/my-business/content/prereqs), [Google local posts](https://developers.google.com/my-business/reference/rest/v4/accounts.locations.localPosts/create).
