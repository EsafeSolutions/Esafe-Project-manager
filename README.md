# ESAFE Project Manager

**Returning to this project? Start with the [build and plan logbook](LOGBOOK.md)** for the current handoff, completed work, open plans, verification history, and next steps.

The Git repository root is the installable Frappe app root: `pyproject.toml`, `frontend/`, and the `esafe_project_manager/` Python package are siblings. Open `C:\Files\Esafe-Project-manager` in GitHub Desktop. Local `research/` clones and `.codex-backups/` are excluded from commits. Do not initialize a separate Git repository inside the Python package.

Development foundation for the [full development plan](docs/DEVELOPMENT_PLAN.md): an ERPNext project workspace with project/task management, reviewed AI planning, CRM/Helpdesk handovers, employee scheduling, inspection checklists and creative planning. Version 0.4.0 is not the full replacement release.

Version 0.3.1 fixes optional GET filters that were sent as literal `undefined`/`null` names on installed Frappe sites. Unfiltered operation pages and project links with no selected task now omit these filters. Application CSS/JS URLs include the release version so upgrades request the new assets. See the [live installation check](docs/INSTALLATION_CHECK.md) for what was observed and what still needs deployment and testing.

Version 0.3.2 includes that board fix and restores existing ERPNext task visibility. My Tasks combines native ToDo assignments with ESAFE ownership. All accessible tasks lists permitted existing work, with project/search filters, completed-task visibility and pagination; standalone tasks can also be opened. No assignment migration or owner backfill is required. Native Task/ToDo permissions remain in force. The local patch must be committed, pushed and deployed before the live site changes.

Version 0.4.0 opens Tasks on **All accessible tasks**, including completed work, and adds opt-in personal Google Calendar connections. Select up to 50 tasks per action or add a task from its details. Chosen tasks become private all-day events in the connected Google account's primary calendar, with one-way title/status/date updates from ESAFE. See [Google Calendar setup](docs/GOOGLE_CALENDAR.md). Deployment, migration, administrator OAuth setup and each user's consent are required; no live Google connection has been verified here.

## Implemented

- Frappe app package, module, authenticated `/esafe` route and application launcher entry.
- ERPNext Project list, creation and lifecycle/health updates.
- Task creation/editing, accountable owner, native Frappe assignment, sections, effort, dates, priority and core status mapping.
- Project task list, board and My Tasks, with search and browser-responsive layouts.
- OpenAI Responses API project planning with structured output and server-side credentials.
- A separate template engine that works without an AI account and is explicitly identified as non-AI.
- Editable plan preview, dependencies, validation, stored drafts and transactional project/task creation.
- Owner-scoped plan access and row locking so retrying Apply returns the same project.
- Local preview with fictional sample data and browser persistence. Preview never calls the production API or OpenAI.
- Optional same-site CRM and Helpdesk connectors, reviewed deal-to-project and ticket-to-task conversion, and permission-aware source links on projects/tasks.
- Immutable internal handover ledger with a unique source-type/record pair and source-row locking for duplicate prevention.
- Employee calendars, availability overrides, task allocations, daily/period workload and exclusive appointments with timezone and conflict validation.
- Project/task checklists, reusable templates, pass/fail results and private photo evidence.
- Project/task planning boards with movable notes, images, video/reference links, task tags, scripts and basic spreadsheet formulas.
- Social content workflow and publishing agenda, with manual publishing and permalink tracking.
- Multi-client social workspaces with provider connection flows, API delivery queue, shared messaging inbox, Google reviews, and GA4/Search Console reporting adapters. See [social manager setup and current limits](docs/SOCIAL_MANAGER.md); live provider connections require staging deployment, credentials, permissions, and verification.
- Separate Google Drive folder links for projects and tasks.
- Per-user Google Calendar authorization, selected task links, background updates, sync status, event removal and disconnect controls.

See [operations setup and behavior](docs/OPERATIONS.md) for permissions, exact feature boundaries, sharing, attachment privacy and staging steps. Boards save revisions rather than merging edits live; documents and tables are intentionally limited. Social API publishing adapters are available through Clients & channels and have not been certified against live accounts. Google Drive API synchronization and HRMS leave synchronization are not implemented.

## CRM and Helpdesk handovers

Open **Integrations** in ESAFE. The CRM tab offers deal-to-project conversion when the deal's status is classified as Won. The Helpdesk tab converts an open or paused, unmerged ticket into a task in an open project. Both flows require source read/write access, normal destination permissions, explicit customer/scope review and a current source revision.

One primary project per deal and one primary task per ticket are supported in this release. Retries return the existing target; they never create another target for the same source. Projects and task drawers show source links only when both sides are accessible. Task completion does not resolve tickets, stop SLA timers, send messages or change CRM stages.

The connectors detect installed apps and schemas at runtime; CRM and Helpdesk remain optional ESAFE dependencies. They must be installed on the **same site** for this version. The preview uses fictional source fixtures and is not evidence of a live CRM connection. See [connector setup and behavior](docs/INTEGRATIONS.md) for permissions, customer mappings, test fixtures and deployment steps.

## Local preview

Requires Node 22.12+ or a compatible modern Node release. This workspace was verified with Node 24.

```powershell
cd frontend
npm ci
npm run dev -- --port 5173
```

Open [the preview](http://127.0.0.1:5173/assets/esafe_project_manager/frontend/). It uses a dedicated browser storage key, `esafe-preview-v1`. Sample records and preview-created work are not ERPNext records. The UI labels this mode clearly. The OpenAI option is disabled here; use Template draft to exercise planning.

```powershell
npm run build
npm test
```

The build emits `app.js`, `app.css` and related assets into `esafe_project_manager/public/frontend/`. Compiled assets are included for this first handoff. Source changes require rebuilding before site deployment.

## Install on a Frappe site

Use a disposable Linux development/staging bench with compatible Frappe 16 and ERPNext 16, not a live customer site. Exact patch compatibility remains to be certified. No bench, database or ERPNext server was available in this Windows workspace.

Once this repository is committed and accessible to your bench, use its actual Git URL or local Git path:

```bash
bench get-app <repository-url-or-local-git-path>
cd apps/esafe_project_manager/frontend
npm ci
npm run build
cd ../../..
bench --site <test-site> install-app esafe_project_manager
bench --site <test-site> migrate
bench build --app esafe_project_manager
bench --site <test-site> clear-cache
```

The app adds only namespaced fields to Project and Task; it does not install or uninstall any research apps. Existing users need a Projects User, Projects Manager or System Manager role plus normal ERPNext document access. Create a Company before creating projects. Open `/esafe` while signed in. Use the Frappe app launcher or the direct route.

After future changes, rebuild frontend assets and run the normal bench migration/build/restart procedure for your deployment. The installation hook idempotently adds missing ESAFE fields and leaves existing customization definitions intact.

## Configure real AI

On the installed site, a System Manager opens **ESAFE Settings**, supplies an OpenAI model ID supporting Responses API structured outputs, enters the API key in the encrypted Password field, and enables AI. No default model or secret is hardcoded. Do not place API keys in frontend environment variables, commits or chat messages.

AI sends the entered brief and planning start date to OpenAI. The site uses `store: false`; provider account policies still govern processing. The planner makes no project writes until Apply. Requests have timeouts and a limit of 10 per user per UTC hour. Failed or refused provider output does not silently become a template draft. API usage can incur provider charges. Validate with non-sensitive test briefs first.

The adapter uses the documented [Responses API structured output format](https://developers.openai.com/api/docs/guides/structured-outputs). It validates task count, dates, finite effort, IDs, dependencies and cycles after generation. It does not claim to calculate actual capacity, holidays, procurement quantities or approved costs.

## Backend verification

Pure planning tests require Python 3.10+ and no Frappe packages:

```bash
python tests/run_tests.py
```

Frappe integration tests require the app installed on an ERPNext test site with a Company and testing enabled:

```bash
bench --site <test-site> run-tests --app esafe_project_manager
```

Those tests exercise AI draft application and handover behavior. The CRM/Helpdesk tests additionally require a won-deal fixture and an active-ticket fixture and skip those scenarios when fixtures/apps are absent. They are included but were not executed in this workspace. Database rollback, concurrent source locking, company permissions, native assignment behavior and deployment must pass on the target bench before production use.

## Layout

```text
esafe_project_manager/      Python package
  api.py                   Permission-checked Project, Task and planner endpoints
  ai.py                    Server-side OpenAI adapter and template selection
  planning.py              Pure validation rules and template generator
  integrations.py          Optional CRM/Helpdesk handover endpoints
  handover_rules.py        Source eligibility, customer confirmation and identity policy
  install.py               Idempotent ERPNext custom fields
  permissions.py           Draft ownership rules
  esafe_project_manager/   Frappe module and DocTypes
  www/                     Authenticated application entry
  public/                  Logo and compiled frontend assets
frontend/src/              Vue pages, components, API adapter and planning validation
tests/                     Runtime-independent Python tests
docs/design/               Design reference and UI verification notes
```

## Current boundaries

The complete development plan remains the product scope. This slice does not implement remote-site connectors, automatic background conversion, multiple delivery targets per source, live collaborative editing, WhatsApp, chatbot, script execution, legacy-app data migration or replacement-app removal. Existing native task dependencies are preserved; the task drawer does not yet edit them. Project kanban movement uses the task editor rather than drag and drop. My Tasks combines native ToDo assignments with the ESAFE accountable owner.

Project/detail lists remain bounded: 100 projects, 500 tasks per project, and 100 picker entries. The Tasks page uses server pagination, 100 tasks per page; personal calendar selection is limited to 50 per action and 500 linked tasks per user. Broader project/picker pagination, more comprehensive per-action UI capability controls, draft resumption, queues for long AI requests, usage accounting, broader access tests and exact version certification remain follow-up work. Google task events use day-level dates; employee appointments use the separate timezone-aware scheduling engine.

No upstream application code has been copied into this slice. The original source-app adoption/license decisions in the final plan still apply before later consolidation. No old app has been uninstalled and no production data has been migrated or changed.
