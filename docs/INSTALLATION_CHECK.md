# Live ERP installation check — 13 December 2026

Follow-up on **14 December 2026**: Planning boards still showed `Project undefined not found`, and My Tasks still used the old ESAFE-owner-only filter. Prepared local **v0.3.2**, including the v0.3.1 filter/cache fix and native task assignment support. The patch has not been committed, pushed or deployed by this check.

Checked the signed-in Chrome ERP session through the computer-use skill. Site: `https://esafe.cloud.esafe.lk/esafe`. No customer records, task statuses, appointments, CRM conversions, settings or provider credentials were created or changed by this check. No update, migration, commit or push was performed.

## Observed on the installed site

| Area | Observed result |
| --- | --- |
| Frappe Cloud app list | ESAFE Project Manager is installed from `EsafeSolutions/Esafe-Project-manager`, branch `main`, commit `53bc18f` |
| Framework / ERPNext | Cloud app list identifies both as version 16.61.0 |
| Launcher and authentication | ESAFE appears in the ERP app launcher and opens in ERPNext mode in the existing signed-in session |
| Projects | Real projects load; an existing project detail opens with its company, lifecycle, task counts and navigation |
| CRM | Existing deals load with Won / noneligible classification; a won-deal review form opens with conversion disabled before confirmation. Actual conversion was not submitted |
| Team schedule | `Project undefined not found` appears; no scheduling writes were attempted |
| Checklists | Same `Project undefined not found` error; photos/completion could not be verified |
| Planning boards | Same `Project undefined not found` error; editing/sharing could not be verified |
| Helpdesk | Integration explicitly reports `Not installed on this site. Remote-site connectors are not configured by this release.` Cloud app list also has no Helpdesk entry |
| AI Planner | Form opens in Template mode. No draft was generated and no OpenAI request was made |
| Appointments / social planner | Not separately verified on the live site; their GET calls use the same optional-filter transport affected by the identified defect |

## Root cause and local patch

The shared frontend request helper converted every GET argument with `String(value)`. An unset project/task filter became `project=undefined` or `task=undefined`, and the backend correctly attempted to read that literal record name. Preview-mode tests bypassed real HTTP serialization, so they did not catch this installed-mode defect.

Local v0.3.1 now omits only `undefined` and `null` GET arguments, while preserving valid empty strings, zero and false. Explicit null values are still preserved in POST bodies, such as clearing a task link. Four new tests use installed Frappe mode with a mocked fetch boundary: unset filters, five operation pages, selected-project/unset-task filters, and POST/CSRF behavior. These are HTTP request construction tests, not live-server responses.

The installed HTML uses release-version query parameters for CSS/JS to request fresh assets after this patch is deployed. The local frontend build succeeds, all 29 frontend tests and 50 Python tests pass, and all 13 DocType controller/schema checks pass. Compiled assets are updated in the repository. This patch is local and has not been verified on the live site.

## Next validation on the site

Commit/push the reviewed v0.3.2 changes and deploy the app update through the site's normal Frappe Cloud process. Reload the ESAFE page after deployment. Confirm unfiltered and project/task-filtered operation pages load without literal `undefined`/`null` parameters.

v0.3.2 My Tasks includes native ERPNext ToDo assignments and ESAFE accountable ownership without creating assignments or changing old task owners. Closed assignments only contribute historical completed/cancelled tasks; a manually closed assignment does not retain an active task. All accessible tasks uses normal Task read permissions and supports project/search/status filtering and pagination, including tasks without a project. Permission restrictions are not bypassed. Native-assignment tests are mocked locally; the included real-site assignment test remains to be run on a disposable bench. Local totals are now 59 Python and 32 frontend tests passing, with a successful production build.

Helpdesk must be installed on this same site before ticket-to-task conversion can be tested. ESAFE AI must be configured and enabled by a System Manager for real AI generation; template mode remains available separately. No secrets need to be sent in chat.

After the patch is live, use clearly identified test records to verify task saves, Drive links, allocations, booking conflicts, checklist photos/completion, board saving/formulas, and approved deal/ticket conversion. Also verify restricted-user access and private-file downloads. Those mutation/security tests were not performed during this read-only check.

## Local browser-helper compatibility

The browser helper initially failed because it retained the old workspace path. A local junction `C:\Files\ESAFE PROJECT MANAGER` now points to `C:\Files\Esafe-Project-manager`; the project itself remains in the new location. This is a local Windows compatibility link and is not part of the deployed app.

## Update prepared — personal calendar, 14 December 2026

Version 0.4.0 includes the board/task visibility fixes, opens All accessible tasks by default, and adds per-user opt-in Google Calendar task links. Local Python/frontend/build and preview checks passed; no new live-site inspection or deployment was performed for this feature. Deploy and migrate this release before the ERP UI changes. Google Calendar also requires administrator OAuth configuration and each user's consent. See [setup and staging checks](GOOGLE_CALENDAR.md).
