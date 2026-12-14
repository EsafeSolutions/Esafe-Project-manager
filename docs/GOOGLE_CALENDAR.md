# Personal Google Calendar — ESAFE 0.4.0

Tasks opens on **All accessible tasks**, including completed/cancelled work and tasks without projects. ERPNext Task read permissions still apply. Use My Tasks for native assignments and ESAFE accountable ownership; search, project filters and 100-row pagination apply to either view. This does not grant additional access to restricted tasks.

Each ESAFE user can connect one personal Google account and explicitly select tasks to add to that account's primary calendar. This connector is separate from the native Frappe Google Calendar/Event connector, and does not change it.

## Deploy and configure

1. Deploy this app release and run `bench --site YOUR-SITE migrate`. Frappe Cloud app updates should run migration; confirm it succeeded. The release adds two internal DocTypes, an ESAFE Settings section and a scheduler hook. Restart app/worker processes as required by the hosting platform; ensure the scheduler and `long` queue workers are running.
2. In [Google Cloud Console](https://console.cloud.google.com/), create/select your organization's project and enable **Google Calendar API**. Configure the OAuth consent screen and audience. While the app is in Testing, add the intended Google accounts as test users. Google may require verification before wider use; testing-mode refresh tokens can expire according to Google's policies.
3. Create an OAuth client of type **Web application**. Register this exact authorized redirect URI for the ERP site:

   ```text
   https://esafe.cloud.esafe.lk/api/method/esafe_project_manager.calendar.oauth_callback
   ```

   Use the actual HTTPS site origin if it differs. The Tasks calendar panel displays the URI generated for that installation. Ensure the site's canonical `host_name` matches its public HTTPS origin.
4. As System Manager, open **ESAFE Settings**, enable personal Google Calendar, and enter the OAuth client ID and client secret. The secret is a Frappe Password field; do not put it in Git, chat or browser source. These credentials are specific to this connector; existing native Google Settings are not modified.
5. In ESAFE **Tasks**, each user chooses **Connect Google Calendar**, selects their own Google account and approves the requested calendar permission. Authorization uses a ten-minute, single-use, session-bound state and PKCE. Refresh tokens stay in encrypted server Password storage; access tokens remain server-side.
6. Tick tasks and choose **Add / update selected**, or open a task and choose **Add / update this task**. Save task edits first. Tasks need a saved start or due date. Up to 50 tasks per action, 500 linked tasks per personal connection.
7. Open **Manage linked tasks** and **Refresh status** to confirm Queued becomes Synced. **Sync now** retries pending/errors and changed task content. Task saves enqueue updates after commit; the scheduler checks every 15 minutes. Worker jobs process ten links per batch and continue in the queue.

## Calendar behavior

- ESAFE creates Google **events**, not Google Tasks. Entries are private, all-day and marked available/transparent. The span includes the task's start and due day; a single available date creates a one-day event. Day-level dates avoid timezone conversion shifts.
- Sent fields: task title, status, date range, native Task ID and authenticated ERP task URL. Task descriptions, customer notes, photos, Drive folders and other users' calendar entries are not copied. The event has no ESAFE-added attendees or invitation emails.
- The OAuth scope is `https://www.googleapis.com/auth/calendar.events.owned`, plus `openid email` to identify the connected account. Google grants access to owned-calendar events; ESAFE only uses deterministic IDs for the user's selected ESAFE task events in `primary`. It does not import or list personal events. Calendar ACLs and Google administrators still control access within Google.
- Sync is one-way from ESAFE. Task title/status/date changes update their linked events. Completion/cancellation remains visible in the event title rather than deleting the entry. Editing a Google event does not update a task; ESAFE-owned fields may be replaced on the next task change or explicit Add / update. Google reminders, location, color and attendees are not replaced by ESAFE's patch.
- Stable event IDs and local unique connection/task links avoid duplicates after retries. Event identity is tied to the link, so native task renames can update the same event. Creation timestamps prevent a deleted task name reused by another record from silently updating the old event.
- Missing Task access pauses updates without sending new task content. Existing Google copies remain until the user removes them. Disabled users and removed Projects roles stop synchronization. Managed links remain available for cleanup when Task read permission is lost, while the user retains ESAFE access.
- If a task date becomes invalid, syncing shows Error and retains the previous Google entry. Correct the task and retry. If a Google event was deleted, remove its ESAFE link and add the task again to obtain a new event ID.
- **Remove event** deletes that selected Google event and its local link, leaving the ERPNext task unchanged. A remote failure keeps the link for retry. **Disconnect** removes local links and encrypted refresh credentials, stopping updates; existing Google entries remain. Remove individual events first if you want them deleted. Google access can also be revoked in the Google account's third-party connections page. Reconnecting after a disconnect starts a new set of links, so relinking tasks can leave older retained events beside new ones.
- **Reconnect** renews authorization for the same Google account without losing links. Connecting a different Google account requires disconnecting the current one first. Turning off the global setting pauses workers without deleting Google entries.

## Verification before rollout

Local preview simulates a fictional account and reports **Preview**, never Synced; it makes no Google requests. Local unit tests mock HTTP, Redis and Frappe and do not certify production OAuth or database locking.

On a disposable ERPNext v16 staging site, run the included app integration tests, then authorize a test Google account and check: add/duplicate retry, due-only and multi-day dates, changed task dates/title/status, worker continuation, native rename, lost Task access, task deletion/name reuse, expired/revoked consent, event deletion, remove, disconnect and reconnect. Verify a second user's links/tokens are inaccessible through generic REST and ESAFE APIs, and confirm token fields are encrypted. Do not remove the currently used project apps based only on preview checks.

Reference: [Google server-side OAuth](https://developers.google.com/identity/protocols/oauth2/web-server), [Calendar scopes](https://developers.google.com/workspace/calendar/api/auth), [event creation and primary calendar](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert), [event patch API](https://developers.google.com/workspace/calendar/api/v3/reference/events/patch). Google Cloud audience and verification requirements depend on the organization's configuration.
