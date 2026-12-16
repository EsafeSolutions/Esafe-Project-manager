# ESAFE Project Manager logbook

Last updated: **16 December 2026 · Asia/Colombo**

Start here when returning to the project. This records builds, plans, decisions, verification, and the next work. **Implemented locally does not mean deployed or verified against live services.**

## Current handoff

| Item | Current position |
| --- | --- |
| Workspace | `C:\Files\Esafe-Project-manager` — installable Frappe app at repository root |
| Stack | Frappe/ERPNext 16; Vue 3, TypeScript, Vite |
| Latest feature work | B008: mandatory ERPNext Customer links; matching project scope; repair existing unlinked clients |
| Where to open it | `/esafe#/social-clients` on an installed site; `#/marketing` for the content calendar |
| Local preview | `http://127.0.0.1:5173/assets/esafe_project_manager/frontend/#/social-clients` while Vite is running |
| Last recorded checks | 16 December: production build passed; 59 frontend tests; 103 Python tests; schema/source checks passed for 65 Python files and 21 DocTypes; `git diff --check` passed |
| Browser checks | Client creation with project selection, connection/setup screens, empty inbox, desktop 1440 × 1000 and mobile 390 × 844. Preview did not connect real providers |
| Working tree | Contains uncommitted edits and new files across multiple tasks. Preserve them; inspect `git status` and `git diff` before changes |
| Latest observed local commit | `16cb0be` — 15 December, “Boards Update.” Later work described here remains in the working tree at this handoff |
| Live deployment evidence | Last documented installed-site observation is 13–14 December. It does not establish the current live version or deployment of subsequent work |
| Immediate next step | Review [social setup](docs/SOCIAL_MANAGER.md), deploy to staging, migrate, configure provider apps, and verify real authorization, permissions, workers, publishing, and inbox behavior |

### Important decisions to retain

- Use internal agency client workspaces first. Client-facing logins and a customer approval portal are not implemented.
- Each client requires an ERPNext Customer. Linked projects must match that Customer and company. Once set, the Customer cannot be reassigned; use a new workspace instead. Existing unlinked clients need repair before channel use. Each client has explicit team members and project links. API publishing rechecks client access and existing Project/Social Post permissions.
- Secrets remain in encrypted server Password fields. Preview stores client records only; it must not save provider tokens or invent connected accounts, metrics, or messages.
- Website connection currently means GA4 and Search Console reporting. WordPress publishing and uptime monitoring are not implemented.
- WhatsApp uses administrator-provided Cloud API credentials. Embedded Signup and broadcast campaigns are not implemented.
- TikTok defaults to draft upload: the creator finishes in TikTok. Direct Post is disabled by default and depends on provider eligibility/approval; this internal app is not certified for that audit.
- The content calendar's Scheduled status alone does not send a post. API deliveries are queued separately under Clients & channels.
- Sending/Needs review means remote delivery may be uncertain. Never blindly retry; verify with the provider and reconcile a known live post.
- Do not remove existing replacement-target apps until feature parity and migration have been verified.

## Open plans

These are recorded follow-ups, not claims of completion or authorization to publish, change credentials, or deploy live.

| ID | Plan | Status | Next acceptance evidence |
| --- | --- | --- | --- |
| P001 | Full ESAFE product and replacement roadmap | Partially implemented | Work through the feature register, compatibility, migration, and acceptance gates in the [master plan](docs/DEVELOPMENT_PLAN.md) |
| P002 | Deploy and verify task visibility, operations, and personal Google Calendar changes | Local implementation recorded; live verification outstanding | Recheck the actual installed revision, test real permissions/assignments, and follow [installation checks](docs/INSTALLATION_CHECK.md) and [Calendar setup](docs/GOOGLE_CALENDAR.md) |
| P003 | Metricool-like social calendar, workflow, and content reporting | Initial local implementation complete — B005 | Provider-backed extensions are tracked separately under P004/P005 |
| P004 | Multi-client Meta/TikTok/Google/WhatsApp/website integrations | Initial adapters and UI implemented locally — B006; staging validation outstanding | Real OAuth, account selection, credential encryption, resource isolation, signed webhooks, queue execution, token expiry/revocation, and known analytics totals |
| P005 | Social manager capabilities beyond the initial integrations | Backlog; individual designs still needed | Rich media uploads/transcoding; comments/history/pagination; full social engagement metrics; client portal/approval history; WhatsApp Embedded Signup, template variables, and opt-in campaign workflows; WordPress publishing if requested |
| P006 | Persistent build/plan logbook for future sessions | Initial implementation complete — B007 | Maintain dated build entries and current handoff after future work |

For P004's exact supported media, limits, API methods, setup, and live test checklist, use [SOCIAL_MANAGER.md](docs/SOCIAL_MANAGER.md). Do not treat its adapters as live-provider certification.

## Build and planning history

Older entries below are reconstructed from repository documents and Git history. Their original checks were not rerun just to create this logbook. Dates indicate the available evidence, not an invented release date.

### B008 · 16 December 2026 · Required Customer association

- **Request:** clients must connect to ERPNext Customers.
- **Changed:** Customer required in the editor, preview validation, server API, and DocType schema. Customer appears in workspace details. Project choices and saved links must match the company/Customer. Existing associations cannot be reassigned; unlinked workspaces remain visible for explicit repair, with channel operations blocked until linked.
- **Verification:** 59 frontend and 103 Python tests passed; source/schema checks passed. Cases cover missing/unknown Customers, mismatched projects, and reassignment. Production build and TypeScript checks passed after correcting a nullable Customer-label lookup. No new browser/live-site verification.
- **Deployment:** local only; migrate the schema on staging and repair previously unlinked clients. No Customer was assigned automatically.
- **References:** [Social setup](docs/SOCIAL_MANAGER.md). Supersedes the optional Customer association in B006.
- **Next:** confirm existing-record repair and real Customer/Project permissions on staging under P004.

### B007 · 16 December 2026 · Project logbook

- **Request:** keep builds and plans easy to read and resume next time.
- **Changed:** created this logbook with the current handoff, stable build/plan IDs, history, open work, document index, and future-entry format. Added root agent instructions and a README entry point.
- **Verification:** checked local Markdown links in the new handoff documents. No application build or test suite was needed for this documentation-only change.
- **Next:** update this record after each meaningful task; keep detailed specifications in their feature documents.

### B006 · 16 December 2026 · Multi-client social integrations

- **Request:** connect websites, Google Business, TikTok, Meta, and WhatsApp and manage multiple clients through APIs.
- **Implemented locally:** client/team/project workspaces; provider settings; session-bound OAuth and account discovery/selection; access checks; encrypted tokens and local disconnect; queued publishing and uncertain-delivery tracking; Facebook/Instagram/WhatsApp text inbox; Google review import/replies; GA4/Search Console reporting.
- **Main code:** `esafe_project_manager/social.py`, `social_providers.py`, `social_rules.py`, six new internal/configuration DocTypes, `frontend/src/socialApi.ts`, and `frontend/src/pages/SocialClients.vue`. Added the scheduler hook, navigation, Google Business post option, tests, and compiled frontend assets.
- **Checks recorded:** build passed; 57 frontend and 100 Python tests passed; source/schema checks passed; diff whitespace check passed. Browser checked client creation, project selection, setup, and desktop/mobile empty states.
- **Boundary:** provider HTTP/Frappe tests were mocked. No live bench, OAuth authorization, social post, message, or provider analytics was verified. WhatsApp onboarding is token-based; TikTok defaults to drafts. Full feature limits are in the [setup guide](docs/SOCIAL_MANAGER.md).
- **Next:** P004 staging validation. Do not claim this build is deployed.

### B005 · 16 December 2026 · Social media manager foundation

- **Request:** begin building a Metricool-like manager covering calendar, publishing, accounts, analytics, and inbox.
- **Implemented locally:** monthly calendar, click-day post creation, unscheduled list, saved workflow/agenda, search and project/platform/status filters, content-count reports, and CSV export with formula protection.
- **Checks recorded at this stage:** build passed; 44 frontend tests passed; browser confirmed date-prefilled composer and content counts.
- **Boundary at that stage:** publishing remained manual; Accounts and Inbox showed unavailable states. B006 subsequently replaced those entry points with links to client workspaces.
- **Next:** initial scope P003 complete; provider follow-up moved to P004.

### B004 · Observed 16 December 2026 · Project templates and other existing edits

- **Evidence:** the working tree already contained project-template catalog/frontend helpers and changes to planning, task details, forms, transport, and board behavior before B006.
- **Boundary:** these edits were preserved. This logbook does not invent their original request, ownership, or individual completion dates. Current aggregate tests include their tests, but that does not certify every behavior or deployment.
- **Next:** inspect the relevant diff and tests before continuing those areas. Add a specific entry when the remaining work and verification are established.

### B003 · 15 December 2026 · Board update checkpoint

- **Git evidence:** `16cb0be` — “Boards Update.”
- **Boundary:** the commit title alone is not a detailed acceptance report. Later uncommitted board changes must be reviewed independently.
- **Next:** use [operations behavior](docs/OPERATIONS.md), existing design screenshots, and the actual diff when continuing board work.

### B002 · 14 December 2026 · Task visibility and personal Calendar follow-up

- **Documented work:** native assignment-aware My Tasks; All accessible tasks with search, project filters, completed work and pagination; selected-task personal Google Calendar authorization and one-way event synchronization.
- **Documented checks:** the historical [verification report](docs/VERIFICATION.md) records 37 frontend tests, 77 Python tests, source/schema checks, and preview workflows at that checkpoint. Those counts are historical and are superseded by B006's later aggregate counts.
- **Boundary:** the [installation report](docs/INSTALLATION_CHECK.md) still observed old installed behavior. Local fixes and Calendar functionality were not established as deployed/live-verified.
- **Git reference:** `73545b5` — 14 December, “bugs”; this is a checkpoint reference, not proof of production rollout.
- **Next:** P002.

### B001 · 10–13 December 2026 · Master plan and application foundation

- **Plan baseline:** the [master development plan](docs/DEVELOPMENT_PLAN.md), dated 10 December, defines the complete intended product, replacement scope, workstreams, and acceptance gates. It explicitly does not certify implemented features.
- **Documented local foundation:** Frappe app packaging, project/task workspace, AI/template planning, reviewed CRM/Helpdesk handovers, scheduling/appointments, checklists/photos, boards, manual social planning, and Drive folder links.
- **Repository checkpoint:** installable app moved to repository root; 13 December history contains `c9a1af6` and `53bc18f`, both “Base.” The verification document records a local checkpoint of 25 frontend and 50 Python tests.
- **Installed-site evidence:** projects and CRM reads worked; operations screens hit the literal `Project undefined not found` filter defect; Helpdesk was absent. The local transport fix omits unset GET filters. See the [dated installation report](docs/INSTALLATION_CHECK.md).
- **Next:** broader parity remains P001; installed-site follow-up is P002.

## Documents to read next

| Question | Source |
| --- | --- |
| What is the complete intended product? | [Master development plan](docs/DEVELOPMENT_PLAN.md) |
| Where is the original root plan? | [Original development plan](ESAFE_PROJECT_MANAGER_DEVELOPMENT_PLAN.md) |
| What can I run/install locally? | [README](README.md) |
| How do social clients and provider APIs work? | [Social manager setup, limits, and API reference](docs/SOCIAL_MANAGER.md) |
| How do scheduling, checklists, boards, and folder links work? | [Operations](docs/OPERATIONS.md) |
| How do CRM/Helpdesk handovers work? | [Integrations](docs/INTEGRATIONS.md) |
| How does personal Google Calendar work? | [Calendar setup](docs/GOOGLE_CALENDAR.md) |
| What was actually observed on the installed site? | [Dated installation check](docs/INSTALLATION_CHECK.md) |
| What older validation/screenshots exist? | [Historical verification](docs/VERIFICATION.md) and [design notes](docs/design/DESIGN.md) |

## Next-session checklist

1. Read Current handoff and Open plans above. Identify the build/plan being continued.
2. Inspect `git status --short` and relevant diffs; preserve unrelated uncommitted work.
3. Read the linked feature document. Recheck live configuration/version when deployment status matters; dated observations can be stale.
4. Implement the requested work and run the checks appropriate to that change. Record whether checks used preview, mocks, staging, or real providers.
5. Update Current handoff and the relevant plan status; add a dated build entry with evidence and the next step. Record a commit/deployment revision only when actually created or observed.

### Future entry format

```markdown
### B009 · YYYY-MM-DD · Short outcome

- Request / related plan: …
- Changed: …
- Verification: exact checks, results, date, and environment; or not run and why.
- Deployment: local only / deployed revision and target / verified live evidence.
- Remaining / next step: …
- References: feature document, relevant files, commit/PR if one exists.
```

Use the next unused ID; `B009` is an example for the next entry after this initial logbook. Record new plans in Open plans with their next unused P ID and distinguish an idea/backlog item from an agreed implementation decision.
