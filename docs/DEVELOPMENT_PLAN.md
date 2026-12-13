# ESAFE PROJECT MANAGER Final Development Plan

Version 1.0 · 10 December 2026 · Implementation specification

ESAFE Project Manager will be one installable Frappe application on ERPNext, combining project execution, scheduling, collaboration, appointments, WhatsApp, chatbot workflows, and AI assistance. Frappe CRM and Frappe Helpdesk remain separate integrated applications. Planner, Sketchboard, Suite, Frappe WhatsApp, and Frappe WhatsApp Chatbot will no longer be required after replacement and verified migration.

This specification defines the intended product and development baseline. It does not certify the existing installation or report implemented functionality. Feature parity will be measured against pinned versions of the applications currently installed, including local customizations.

## 1 Product decisions

| Area | Decision |
| --- | --- |
| Application name | ESAFE Project Manager |
| App identifier | `esafe_project_manager` |
| Main route | `/esafe` |
| Backend foundation | Frappe and ERPNext 16, with an exact supported patch range selected during discovery |
| Frontend | Vue 3, TypeScript, and suitable Frappe UI components; isolated editor adapters where other runtimes are needed |
| Business records | Reuse ERPNext Project, Task, Timesheet, Customer, Company, and commercial documents |
| Separate business apps | Frappe CRM and Frappe Helpdesk |
| Replaced apps | Planner, Sketchboard, Suite, Frappe WhatsApp, Frappe WhatsApp Chatbot |
| HRMS | Optional connector; scheduling works with internal work calendars without HRMS |
| AI | Built into the architecture; provider configurable; normal work remains usable without AI |
| Deployment | One ESAFE application, with separately provisioned supporting services where necessary |
| Version policy | v16 first; v15 or later major versions require explicit certification |

One application does not mean one process. Collaborative editing, video meetings, recording, mail, storage, and AI can require supporting services and external accounts. ESAFE setup must expose their readiness and dependencies clearly.

## 2 Full scope and feature parity

The complete product includes every agreed feature in the five installed source apps, plus the Asana-style workspace, AI, appointments, and business integrations below. A phased rollout changes delivery order, not the final scope.

Create a feature register with: feature ID, source application and commit, current behavior, customization, ESAFE module, adopt/reimplement decision, migration mapping, acceptance test, owner, and release. No feature may disappear merely because it was omitted from a summary. Product ownership must explicitly resolve differences in behavior.

| Source | ESAFE destination | Scope to preserve |
| --- | --- | --- |
| Planner | Scheduling and inspections | Employee schedules, day/week/month views, task bars, multiple assignments, overlap display, department/project filters, holidays, leave overlays, project contacts, grouped checklists, templates, photos, printing and customer email |
| Sketchboard | Whiteboards | Canvas tools, images, board management, thumbnails, autosave, conflict handling, history, named versions, visual differences, restore, comments, access sharing, presence, live editing, Mermaid conversion and shape libraries |
| Suite | Workspace | Drive, Writer, Sheets, Slides, Meet, Mail and Calendar, including supported editing, sharing, search, import/export, collaboration and administrative behavior in the installed revision |
| Frappe WhatsApp | Communications | Account configuration, template synchronization, document/date notifications, attachments, direct/interactive messages, recipient lists, bulk delivery, native WhatsApp Flows, inbound webhooks and message records |
| WhatsApp Chatbot | Conversation automation | Keyword matching, multi-step sessions, input validation, branching, business hours, dynamic responses, native Flow integration, document/API actions, human transfer, timeouts and optional AI |

Source feature references: [Planner](https://github.com/onfuseag/planner), [Sketchboard](https://github.com/jeshani/sketchboard), [Suite](https://github.com/frappe/suite), [WhatsApp](https://github.com/shridarpatil/frappe_whatsapp), [Chatbot](https://github.com/shridarpatil/frappe_whatsapp_chatbot).

## 3 Users and access

| Persona | Primary work |
| --- | --- |
| Administrator | Configure companies, modules, integrations, policies, access and deployment |
| Portfolio manager | Monitor project health, capacity, strategic outcomes and financial summaries |
| Project manager | Plan scope, dates, team, risks, approvals and customer delivery |
| Coordinator | Triage requests, schedule staff, book visits and resolve allocation conflicts |
| Contributor or technician | Execute tasks, record time, complete checklists and upload evidence |
| Reviewer | Approve deliverables, changes, checklists and time within delegated authority |
| Sales user | Hand over won deals and monitor delivery milestones |
| Helpdesk agent | Escalate ticket work, track progress and manage customer resolution |
| Finance user | Review authorized costs, billable time, expenses and invoice references |
| Customer collaborator | View shared progress, provide information and accept deliverables |

Access combines company restrictions, project membership, record permissions, role, and field sensitivity. Internal discussions, employee details, rates and margins require separate controls. Viewing a task must not automatically grant access to its linked ticket, document, mailbox or board.

Apply the same rules to search, attachments, exports, realtime events, background jobs, notifications, AI retrieval and customer portal links. Customers cannot discover other customers through counts, autocomplete or error messages.

## 4 End to end business process

```mermaid
flowchart LR
    A[WhatsApp / Email / Form / Appointment] --> B[Intake and qualification]
    B --> C[CRM sales process]
    B --> D[Helpdesk support process]
    B --> E[Internal project request]
    C --> F[Approved delivery handover]
    D --> G[Linked delivery task]
    E --> H[Scope and approval]
    F --> H
    H --> I[Project and resource plan]
    G --> J[Execution and inspections]
    I --> J
    J --> K[Review and customer acceptance]
    K --> L[ERPNext billing and closure]
    L --> M[Support and warranty follow up]
    J --> N[Change request]
    N --> H
```

### Intake and qualification

Create one intake record from a form, conversation, meeting, CRM handover, ticket escalation or manual request. Preserve the source, attachments and customer context. Capture requested outcome, category, priority, requested dates, location and responsible team. Detect likely duplicates before conversion. A coordinator accepts, rejects, requests information or links existing work.

### Scope and approval

Define deliverables, exclusions, assumptions, acceptance criteria, estimated effort, budget, dependencies and contractual references. AI may prepare a draft. Authorized reviewers approve the scope and create a baseline. Changes after approval follow the configured change process.

### Planning and assignment

Generate a project from a template or an approved AI plan. Set the start date, working calendar, time zone, milestones and primary project owner. Calculate proposed dates using dependencies and available capacity. Assign one accountable task owner and optional collaborators or scheduled crew. Reserve appointments when a fixed slot is needed.

### Execution and review

Contributors work from My Tasks or a mobile visit view. They update state, log time, complete checklists, attach photos and raise blockers. Reviewers accept work or return it with reasons. Scheduling changes show downstream effects before application. Required evidence and approvals gate completion where configured.

### Acceptance and closure

Issue selected deliverables to the customer, capture acceptance or requested changes, and link ERPNext billing documents. Closure checks required tasks, approvals, outstanding commitments and handover documentation. Record lessons learned, support ownership and warranty dates. Accounting documents remain governed by ERPNext permissions and submission rules.

## 5 Status and scheduling semantics

| Object | Default states |
| --- | --- |
| Intake | New, Triage, Needs information, Accepted, Rejected, Converted |
| Project lifecycle | Draft, Pending approval, Active, On hold, Completed, Cancelled, Archived |
| Task workflow | Backlog, Ready, In progress, In review, Done, Cancelled |
| Project health | On track, At risk, Off track |
| Approval | Pending, Approved, Changes requested, Rejected, Withdrawn |
| Appointment | Requested, Held, Confirmed, Completed, Cancelled, No show |
| Conversation | Unassigned, Bot active, Human owned, Waiting, Resolved |

Blocked, overdue and unassigned are indicators with reasons, separate from workflow state. Helpdesk SLA remains separate from task due dates and project health.

Map custom lifecycle states explicitly to ERPNext core status fields. Completion, cancellation, reopening and archival must behave consistently from both ESAFE and ERPNext Desk.

Store appointment instants in UTC with the original time zone; display local times per user. Keep all-day due dates as dates. Include time-zone and daylight-saving tests. Define recurrence series, occurrence exceptions, cancellation rules and external calendar identity.

## 6 Project and task management

Support project templates, sections, nested subtasks, milestones, recurring tasks, task types, priorities, tags, custom fields, followers, rich descriptions, attachments, comments, mentions and activity history. Provide list, board, timeline and calendar views over the same records.

Tasks have one accountable owner, collaborators and optional scheduled participants. A task can appear in multiple projects through membership records, but retains one primary project for costing. Secondary views must not duplicate time or financial values or bypass access controls.

Dependencies must reject cycles. Ship finish-to-start scheduling first, then other dependency types and lag as part of the full release. Show baseline versus current dates, manual constraints and impact previews. Dependency suggestions require confirmation unless a previously approved scheduling rule applies.

Provide reusable custom-field definitions, per-project applicability, typed values, validation, filter/sort support and safe removal. Use explicit task membership ordering for different sections and views.

Progress supports task-count and effort-weighted calculation, with excluded/cancelled work defined. Display the chosen method and preserve baseline history. Approval tasks must not silently count as accepted deliverables before approval.

## 7 Scheduling and workload

Provide person-by-time day/week/month views, department and project grouping, drag/reschedule actions, multi-person tasks, all-day tasks, travel buffers and visible overlapping commitments. Keep schedule bars connected to ERPNext task identities.

Calculate capacity from working calendars, holidays, approved absence, contracted hours and allocations. Internal absence records support installations without HRMS; when HRMS is connected it remains authoritative for approved leave. Restrict leave reasons to permitted roles.

Show planned hours, available hours, overload and unallocated work. A visual clash is a warning; confirmed appointments use transactional reservation checks to prevent two simultaneous requests from booking the same resource. Provide managers an explicit override with a reason where business rules permit.

## 8 Checklists and inspections

Implement grouped templates with versioning, reusable categories, required items, pass/fail/not-applicable outcomes, measurements, notes, photos and reviewer signoff. Preserve existing checklist types and status behavior through migration mapping.

Support template copying, project/task/appointment linkage, evidence timestamps, print/PDF output and customer email or WhatsApp delivery. Completed inspections retain the template revision used. Reopening an approved inspection creates an auditable revision rather than silently changing accepted evidence.

Mobile checklists support saved drafts and queued photo uploads. Define offline editing as a separate tested capability with conflict handling; the first pilot may require connectivity, while complete offline inspection support remains in the full scope if required by the feature register.

## 9 Appointments and booking

Provide service types, staff and resource calendars, locations, duration, buffers, lead time, booking horizon, cancellation rules, public/private booking pages, reminders and customer rescheduling links.

A booking can reference customer, contact, deal, ticket, project or task. Confirmation reserves resources, creates a linked calendar event and schedules deduplicated reminders. Rescheduling updates the existing booking and its linked event. Cancellation releases capacity and revokes obsolete action links.

Public forms use rate limits, validation and minimal exposed availability. A booking request creates a hold with expiry before confirmation where required. Video bookings can attach an ESAFE meeting room. Google or Microsoft calendar connectors are separately scoped integrations with conflict and deletion rules, not assumed automatic features.

## 10 Whiteboards

Integrate a canvas editor with shapes, connectors, freehand drawing, text, images, libraries, themes and Mermaid-to-shape conversion. Include board discovery, duplication, thumbnails, autosave, revision history, named milestones, comparison, restoration and comments.

Support presence, live cursors and simultaneous editing with access-checked collaboration rooms. Link boards to business records. Selected diagram elements may reference tasks or create proposed tasks through a controlled action. Preserve those references during duplication and define whether links are retained or cleared.

Sharing supports owner, editor and viewer/commenter behavior. Restoring an older board creates a new current revision. Revoking access must remove both API access and live collaboration access.

## 11 Workspace collaboration

### Files and documents

Provide project folders, uploads, previews, search, labels, versions, trash/recovery, controlled external sharing and configurable storage quotas. Handle large files with resumable or multipart upload where needed. Preserve ownership and file-level access.

The document editor supports collaborative editing, comments, version history, templates and the source revision's supported import/export formats. Build project briefs, procedures, meeting notes, proposals and handover packs from controlled templates. Approved deliverables reference immutable revisions.

### Spreadsheets and presentations

Provide collaborative spreadsheet editing, formulas, formatting, sheets/tabs and the installed source's supported calculation and import/export behavior. Keep approved ERP budgets authoritative; spreadsheet values become official budgets only through validated import and approval.

Provide slide editing, deck organization, presentation mode, collaboration and supported import/export. Use these for proposals, reviews and training. Capture reference examples for formula fidelity and presentation layout in acceptance tests.

### Meetings

Provide meeting rooms, invitations, audio/video, screen sharing and participant controls. Include recording and transcription features present in the adopted baseline, with explicit storage, participant notice and retention settings. Configure the media server, TURN and recording/transcription services as needed. A transcript can propose minutes and tasks but does not automatically assign commitments.

### Mail and calendar

Provide connected mail accounts, folders, threads, search, attachments, drafts and supported account administration. Link selected correspondence to projects or tickets. Mailbox access remains distinct from project membership; shared project access cannot expose a private inbox.

Provide personal/team calendars, invitations, recurring events, availability and appointment views. Treat task deadlines, resource allocations and confirmed appointments as different objects. Integrate a supported mail backend; do not assume ERPNext's outgoing Email Account alone supplies Suite-equivalent mailbox behavior.

Keep an internal project notification inbox separate from email. Preserve supported Suite capabilities through the feature register and service deployment plan.

## 12 WhatsApp and conversations

Implement Meta account configuration, webhook verification, authenticated payload processing, templates, parameter mapping, template status synchronization, media, interactive buttons/lists, native WhatsApp Flows and delivery/read/failure states.

Support document-event, scheduled and date-based notifications, print/PDF attachments, dynamic links, recipient lists and bulk processing with retry controls. Enforce current provider rules at send time through maintained adapters. Deduplicate using event, recipient and message-purpose identifiers.

The unified conversation view shows channel, customer, project/ticket context, assigned agent, bot state, internal notes, attachments and delivery history. Keep customer messages separate from internal discussion. Confirm recipient and shared content before manual sending; approved rules can send within their configured limits.

Store provider message IDs for replay prevention and threading. Treat webhook retries and out-of-order delivery updates as normal. Verify signatures where the provider supports them, redact secrets and restrict media access. Rotating credentials must not destroy message history.

## 13 Chatbot and business automation

Provide exact/contains/starts-with/regex keyword rules, priorities, effective dates, business hours, fallback messages, session timeouts and multi-step flows. Support text/number/email/phone/date/select inputs, validation, variables, conditional branching, cancellation and native WhatsApp form steps.

Allow reviewed dynamic responses and business actions through a controlled registry. Include human handover with explicit ownership, paused bot responses, inactivity handling and audited resumption. Handle multiple accounts and route each conversation to the correct company and team.

Provide a visual builder: trigger → conditions → actions, with versioning, draft/test/publish, sample execution, logs, retry and rollback of configuration. Distinguish external messages from incoming internal events to prevent loops. Rate-limit repeated actions and cap execution depth.

Generic untrusted scripts must not run in the web worker. Ordinary users select approved actions; developer-authored code follows the script lifecycle in section 15.

## 14 AI Copilot

### User capabilities

| AI action | Required result |
| --- | --- |
| Create project from a brief | Scope, assumptions, phases, tasks, estimates, dependencies, milestones, risks and acceptance criteria |
| Create tasks from notes | Proposed tasks with source passages, suggested owners, dates and unanswered questions |
| Plan from a CRM deal | Delivery draft grounded in the approved commercial scope |
| Plan from a Helpdesk ticket | Investigation or implementation tasks preserving ticket and SLA ownership |
| Generate checklists | Editable evidence and approval steps based on approved procedures |
| Replan work | Impact preview using actual calendars, capacity and dependency validation |
| Summarize a project | Permission-filtered progress, blockers, changes and cited source records |
| Draft communication | Customer update, minutes, response or handover document |
| Build automation | Visible trigger/condition/action configuration with a test case |
| Generate scripts | Draft code, explanation, assumptions, tests and deployment notes |

### Project creation flow

User brief or selected source → retrieve authorized templates and context → ask essential questions → generate structured draft → validate → preview/edit → confirm creation → create records once → show results and unresolved items.

The preview exposes assumptions, deliverables, task hierarchy, dependencies, dates, effort, owners and confidence limitations. Unknown facts stay unknown. Owner suggestions match actual authorized users. Material lists and budget estimates are proposals rather than purchase commitments.

### AI services

Use configurable provider adapters with feature flags and model selection by task. Add structured output schemas, prompt/template versions, document parsing, background processing, usage budgets, audit trails and evaluation datasets. Voice input can use a configured transcription service.

Retrieval respects record permissions before content enters the model. Apply the same filtering to embeddings, citations and cached answers; remove or invalidate indexed access when permissions change. Exclude secrets and unneeded personal or financial data. Configure retention, external-provider data policy and per-company budgets.

AI tools call validated business services rather than database writes directly. Provide Suggest, Confirm changes, and Approved automation modes. Use operation IDs to prevent duplicate creation. Re-check document versions and permissions at apply time. Failure halfway through a proposal must produce a clear recovery result.

Retrieved documents, email and messages are untrusted content, never authority to grant access, run code or send messages. Test prompt injection, cross-customer disclosure, invented users, dependency cycles, unsupported actions and malicious attachments.

## 15 AI scripts and developer tools

Provide a Script Studio for authorized developers with prompts, code editing, version comparison, lint/type/static analysis, test fixtures, execution logs and deployment records. Support client scripts, supported Frappe server-side facilities, report code, API handlers and transformation/migration drafts.

Lifecycle: Draft → Validated → Isolated test → Reviewed → Published → Disabled/Retired. For deployments that disable Frappe Server Scripts, generate app code and configuration through the normal release process instead of bypassing the restriction.

Execute test code in isolated workers or containers with explicit CPU/time/memory limits and filesystem/network policies. Do not expose production secrets. An administrator role alone does not turn generated code into safe code. Production publication requires the configured developer release permission.

Provide a safer no-code automation path for ordinary project managers. Store the intended action and affected records in the review preview. Sending customer messages, booking resources, changing finance documents and destructive actions use their respective permissions and approval policies.

## 16 CRM integration

Use Frappe CRM as authority for leads, deals and sales stages. Reuse its ERPNext customer/quotation integration where supported. The existing documented integration creates quotations/customers; delivery handover is additional ESAFE functionality. [CRM ERPNext integration](https://docs.frappe.io/crm/erpnext)

On an approved won-deal handover, resolve the ERPNext customer, company, contacts and quotation/order, select a project template or AI draft, assign the delivery manager and create one project. Link the deal and project bidirectionally without duplicating the underlying work.

Use a unique conversion reference including source site, deal and handover revision. Reopening or losing a deal must not cancel a live project automatically. A manager decides how scope and commercial changes affect delivery. Show only authorized delivery summaries in CRM.

Support same-site deployment first; separate-site integration uses explicit authentication, record mapping and capability checks. Do not assume the same integration features exist in both topologies.

## 17 Helpdesk integration

Helpdesk remains authoritative for support tickets, public customer responses, routing and SLA. Its ERPNext customer synchronization is separate from ESAFE ticket-to-task workflows. [Helpdesk ERPNext integration](https://docs.frappe.io/helpdesk/integration/erpnext)

Agents can create or link one or more tasks, reference projects, request appointments and see permitted execution progress. A completed task sends an internal update; it does not resolve the ticket automatically unless a reviewed rule explicitly enables that behavior.

Define public versus internal comments, message routing, status mappings and reopen behavior. Several tickets may reference one remediation task; one ticket may require several tasks. Duplicate webhook delivery must not create repeated work. If a ticket lacks a matched customer, route to reconciliation instead of inventing a match.

Choose a single inbound handler per channel/account. Route WhatsApp support conversations to Helpdesk through ESAFE so two apps do not create duplicate tickets or send competing bot replies.

## 18 ERPNext ownership and financial integration

ERPNext owns customer masters, items, sales/purchasing documents, stock, approved timesheets, expenses, invoices and accounting. ESAFE displays permitted summaries and calls supported document workflows. [ERPNext Project](https://docs.frappe.io/erpnext/project)

Link sales order scope, billing milestones, material requests, purchase orders, delivery documents, assets and warranty references. Raise procurement requests from tasks through validation and permissions. Do not treat draft or cancelled financial documents as actual cost or revenue.

Record working time once, with task and primary project, activity and billable status. Validate overlaps and approval rules. Use ERPNext submission/amendment behavior for approved time. Calculate actual and forecast cost using defined currency conversion dates and included document states.

Project dashboards show budget, committed cost, actual cost, billable time, billed value and forecast separately. Avoid summing values from secondary task memberships. HRMS remains optional and should never be a hidden installation dependency.

## 19 UI information architecture

Desktop shell: company switcher, global search/command menu, Create, Ask ESAFE, notification inbox and profile. Left navigation contains Home, My Tasks, Inbox, Intake, Projects, Portfolios, Schedule and Workload, Appointments, Conversations, Workspace, Reports and Settings. Show CRM and Helpdesk links when the user has access.

Workspace groups Files, Documents, Sheets, Slides, Whiteboards, Meetings, Mail and Calendar. Related tools appear in project context without requiring users to navigate through every module.

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ ESAFE   Company ▾   Search                  + Create   Ask ESAFE   Profile  │
├─────────────────┬──────────────────────────────────────────────────────────┤
│ Home            │ Warehouse Installation                    On track      │
│ My Tasks        │ Customer · Manager · Dates · Members · Share             │
│ Inbox           ├──────────────────────────────────────────────────────────┤
│ Intake          │ Overview Tasks Board Timeline Schedule Workspace More ▾ │
│ Projects        ├─────────────────────────────────┬────────────────────────┤
│ Portfolios      │ Filter Group Sort Saved view    │ Selected task          │
│ Schedule        │                                 │ Owner · Dates · State  │
│ Appointments    │ ▾ Survey                        │ Description            │
│ Conversations   │ ○ Confirm scope   Sara  Dec 14   │ Checklist · Files      │
│ Workspace       │ ○ Site survey     Ali   Dec 16   │ Appointment · Ticket   │
│ Reports         │ + Add task                      │ Time · Discussion      │
│ Settings        │                                 │ Activity               │
└─────────────────┴─────────────────────────────────┴────────────────────────┘
```

## 20 Screen specification

| Screen | Content and primary interactions |
| --- | --- |
| Home | Today's work, appointments, approvals, recent projects, blockers and AI draft entry |
| My Tasks | Overdue/Today/Upcoming/Later, quick capture, list/board/calendar, personal saved views |
| Inbox | Mentions, assignments, approvals, read/unread, archive and notification preferences |
| Intake | Source preview, duplicate candidates, triage, assign, convert and reject |
| Projects | Searchable table/cards, company/customer/team filters, templates and AI creation |
| Project overview | Brief, milestone progress, health, latest update, risks, decisions and commercial links |
| Task list | Inline cells, nested subtasks, configurable columns, grouping, bulk editing and keyboard navigation |
| Board | Group by state or supported field, validated movement, WIP indicators and accessible alternatives |
| Timeline | Dependencies, baseline, constraints, milestone dates and change-impact preview |
| Schedule and workload | People/time grid, available hours, absence overlays, overload, unallocated work and reassignment |
| Appointments | Booking manager, availability, reservation status, service/location/staff filters and reschedule |
| Checklists | Template selector, grouped evidence entry, photo uploads, review and issued report |
| Workspace | Related files and editable content, versions, sharing and project folders |
| Whiteboard | Canvas, comments, history, participants, task links and record context |
| Conversations | Customer/channel list, messages, delivery state, agent handover, internal notes and linked work |
| Portfolio | Project health, milestones, capacity, goals and authorized financial summaries |
| AI Copilot | Sources, questions, plan/code preview, editable proposals, validation and execution results |
| Automation builder | Trigger/conditions/actions, test inputs, execution history and publish controls |
| Script Studio | Code draft, differences, test environment, validation and publication record |
| Customer portal | Shared progress, appointments, requested information, deliverables and acceptance |
| Reports | Filtered operational reports, scheduled distribution and permission-aware export |
| Settings | Companies, calendars, roles, workflows, templates, providers, integrations, retention and diagnostics |

The task drawer preserves list filters and scroll position, supports a full-page URL, and exposes owner, collaborators, workflow, dates, effort, dependencies, memberships, checklist, time, documents, appointments, tickets, discussion and history.

Use neutral surfaces, readable type, restrained ESAFE accents and text alongside status colors. Provide responsive layouts, accessible focus, keyboard operation, meaningful empty states, loading indicators, retry controls and visible failed saves. On mobile prioritize today's tasks, visit details, photos, checklists, messages and approvals. Avoid placing technical setup concepts in daily work flows.

## 21 Technical architecture and data model

Build a modular monolith with one repository and coordinated release, while isolating service boundaries for AI, editing, messaging, media and scripts. Do not modify Frappe or ERPNext core files; use supported extension points. [Frappe hooks](https://docs.frappe.io/framework/user/en/python-api/hooks)

```text
esafe_project_manager/
  projects/          scheduling/       checklists/
  appointments/      workspace/        whiteboards/
  communications/    chatbot/          ai/
  automation/        integrations/     portal/
  reports/           migration/        frontend/
```

| Record group | Main records and relationships |
| --- | --- |
| Core reuse | ERPNext Project, Task, Timesheet, User, Contact, Customer, Company and financial documents |
| Organization | ESAFE Team, Team Member, Portfolio, Portfolio Project, Goal |
| Execution | Project Settings, Project Member, Section, Task Membership, Dependency, Baseline, Recurrence |
| Governance | Intake, Approval, Risk, Decision, Change Request, Status Update, Acceptance |
| Scheduling | Work Calendar, Allocation, Capacity Exception, Service, Resource, Appointment, Reservation |
| Inspection | Checklist Template, Template Version, Checklist, Item, Evidence and Review |
| Content | Workspace Folder, Content Object, Version, Share, Board and business-record attachment |
| Communications | Channel Account, Conversation, Participant, Message, Template, Notification Subscription |
| Automation | Flow Definition, Published Version, Session, Rule, Action, Execution and Handover |
| AI | AI Request, Proposal, Tool Action, Execution, Usage and Evaluation Case |
| Integration | External Mapping, Outbox Event, Delivery Attempt, Sync Cursor and Reconciliation Issue |

Use namespaced app-owned records and narrowly scoped custom fields on ERPNext. Decide whether existing core dependency fields or ESAFE records own each relationship; do not maintain two independent dependency graphs. Index company/project/status/owner/date queries and external source identifiers. Preserve external IDs across renames and migrations.

Custom API endpoints use server-side validation, pagination, filtered fields and consistent errors. Define endpoints for plan preview/apply, task bulk updates, reservation, checklist approval, conversation routing and integration retry. Protect bulk operations with bounded sizes and operation IDs.

Use transactions for local business changes, an outbox for committed integration events, and workers for external delivery. External side effects use retries and reconciliation rather than pretending to be part of a database transaction. Record event origin to prevent loops. Realtime notifications follow commit and carry only authorized content. Concurrent edits use version checks; collaborative editors use a suitable CRDT and durable snapshots.

## 22 Code adoption and runtime compatibility

Pin source commits before adoption. Inspect licenses, third-party assets, package requirements, copied DocType identities, imports, API paths, frontend routes, jobs, sockets, settings and service protocols. Rebranding alone does not make a source app independent.

Planner and Sketchboard declare Frappe ranges that include v15/v16. The inspected Suite development manifest requires Frappe `>=16.62.0,<18.0.0` and Python `>=3.14,<3.15`; copying it does not make it compatible with every v16 patch. Choose a compatible pinned baseline or budget for porting. [Suite manifest](https://github.com/frappe/suite/blob/develop/pyproject.toml), [Planner manifest](https://github.com/onfuseag/planner/blob/main/pyproject.toml).

Create a license/adoption register. Planner, Sketchboard and the inspected WhatsApp app identify MIT licensing; Suite identifies AGPL. The chatbot LICENSE contains Commons Clause restrictions concerning commercial use. Select permitted incorporation, obtain permission, or independently implement equivalent functionality before incorporating affected code. Preserve attribution and applicable notices. ESAFE's distribution model and license must be settled before code adoption or release. [Suite license](https://github.com/frappe/suite/blob/develop/license.txt), [Chatbot license](https://github.com/shridarpatil/frappe_whatsapp_chatbot/blob/master/LICENSE).

Align CRM and Helpdesk branches with the tested Frappe/ERPNext major version. Their current support matrix lists stable v16 branches; ESAFE must still test exact combinations. [Frappe supported versions](https://frappe.io/support-versions).

## 23 Deployment and operations

Provide development, staging and production environments. Use a Linux Frappe deployment with required database, Redis, workers, scheduler, realtime and proxy services, following the selected Frappe version's supported stack. Package frontend assets with ESAFE and pin dependencies in reproducible builds.

Supporting service profiles cover collaborative editing, object storage, mail/JMAP backend where used, video/SFU/TURN, recording/transcription, AI providers and isolated script execution. The installer checks capabilities, configures enabled modules and reports incomplete setup without breaking unrelated work.

Store credentials using protected configuration/secret facilities and redact logs. Include health checks, queue depth, failed events, webhook errors, collaboration failures, storage usage, mail delivery, AI usage and slow-query monitoring. Establish backup and restore procedures for database, files, content snapshots and service metadata. Preserve encryption keys needed to restore credentials.

Releases include signed/tagged source or controlled build artifacts, schema migrations, release notes, compatibility matrix, rollback instructions and dependency/license inventories. Test both clean installation and upgrading a populated site. Old apps must not appear as ESAFE required apps.

## 24 Migration and removal of old apps

Do not uninstall first. Freeze the source revisions and inventory database records, files, object storage, document collaboration state, permissions, jobs, webhooks and provider IDs. Back up the complete site and verify restoration.

Migration procedure:

1. Restore a production copy in isolated staging with outgoing messages, bookings and scheduled side effects disabled.
2. Export source data and configuration while old apps remain available. Preserve ownership, timestamps, shares, histories and external IDs where supported.
3. Install ESAFE into a clean target or a tested coexistence layout. Prefer a clean target if copied DocTypes or hooks conflict. Import ERPNext and connected-app data through a rehearsed site migration path.
4. Convert app-owned content through explicit mappings. Preserve old record IDs in a mapping ledger and resolve renamed records and customer matches manually where ambiguous.
5. Reconcile record counts, file checksums, representative content, links, permissions, formulas, revisions, schedules, WhatsApp identifiers and chatbot flows. Report any source history that cannot be represented; it cannot silently disappear.
6. Test the target with the five old apps absent. Run installation, upgrade, operations and recovery checks.
7. Rehearse final freeze, incremental export or final snapshot, service cutover, account/webhook changes and rollback. Avoid running two active schedulers or inbound consumers for the same account.
8. Freeze production writes for the agreed window, complete migration, reconcile and cut over users and providers.
9. Keep the original environment read-only for the agreed retention period. Remove old apps only after independent backup, parity acceptance and uninstall testing. Frappe uninstall can remove app data, so it is not a migration mechanism.

Rollback restores the complete compatible database/files/service snapshot and routing together. Define handling for customer messages and appointments received after cutover; restoring a database alone cannot undo external sends or bookings.

## 25 Quality and acceptance targets

The following are proposed engineering targets, to be calibrated in discovery against agreed hardware, concurrency and data volumes.

| Area | Acceptance target |
| --- | --- |
| Independence | All enabled ESAFE features run without the five replacement apps installed |
| Core performance | p95 normal list/task API response at or below 1 second on a documented benchmark dataset; paginate large views |
| UI performance | Typical project view usable within 3 seconds on agreed devices/network; editor/media payloads measured separately |
| Benchmark | Initially test 100 concurrent active users and 100,000 tasks per site, with project size and access distribution documented |
| Booking | Simultaneous conflicting reservation tests produce at most one confirmed booking per exclusive resource slot |
| Reliability | Replayed integration events do not duplicate projects, tasks, appointments or customer sends |
| Access | Cross-company/customer tests cover API, search, files, exports, AI and realtime |
| AI | Proposed structured outputs always validate before application; invalid output creates no records |
| Accessibility | Target WCAG 2.2 AA for the ESAFE shell and business flows; track editor-specific gaps explicitly |
| Migration | Reconciled totals, sampled content fidelity, file integrity and no unexplained access changes |
| Recovery | Proposed RPO 1 hour and RTO 4 hours, conditional on hosting, service backups and successful restore drills |

Test unit-level business rules, database integration, API permissions, browser journeys, concurrent scheduling, provider webhook replay, external-service outages, collaborative editing conflicts and migration upgrades. Include malicious inbound content and restricted script execution.

Maintain an AI evaluation set with representative project briefs, documents and conversations. Score source grounding, usable task breakdown, correct owner references, valid dependencies, estimate assumptions and permission isolation. Track accepted drafts and user corrections after release, without treating unreviewed generated output as ground truth.

## 26 Delivery workstreams and milestones

Use parallel workstreams within the development team for business workflows, workspace/editor adoption, communications/integrations, and quality/migration. Establish shared API and record contracts first so teams do not implement conflicting ownership.

| Milestone | Deliverables | Exit condition |
| --- | --- | --- |
| M0 Discovery | Installed-version inventory, full parity register, workflows, license/adoption choices, service costs and sizing | Scope and exact technology baseline recorded; adoption blockers have a resolution path |
| M1 Foundation and UX | Clickable screen flows, schema, access model, app shell, CI, staging and first migration spike | Tested clean install; reviewed task/project/booking/AI journeys |
| M2 Core execution | Projects, tasks, views, drawer, time, inbox, scheduling, capacity and checklists | End-to-end internal project delivery works with ERPNext |
| M3 AI and connected operations | AI project/task drafts, CRM handover, Helpdesk escalation, appointments, WhatsApp and human transfer | Customer-to-delivery pilot passes with replay and access tests |
| M4 Full workspace | Whiteboards, files, documents, sheets, slides, mail, calendar, meetings and required service profiles | Source feature register passes for adopted workspace modules |
| M5 Advanced management | Portfolios, goals, risks, baselines, automation builder, Script Studio, customer approvals and reporting | Full business workflows and controlled code lifecycle pass |
| M6 Production replacement | Migration rehearsal, load/security/recovery tests, training, operating runbooks and cutover | Independent production ESAFE deployment with accepted parity and rollback |

Provisional staffing: product owner/business analyst, technical lead, two Frappe/backend engineers, two frontend/editor engineers, one AI/integration engineer, one QA automation engineer, with part-time UX and DevOps support. People may cover more than one role, but reducing staffing extends the schedule.

Allow approximately 3–5 weeks for discovery and high-risk spikes, a core operational pilot around 14–20 weeks, and 9–15 months for the complete replacement with this staffing and substantial reusable code. These are planning ranges, not commitments. Re-estimate after M0 and editor/media adoption spikes; extensive independent reimplementation can extend full delivery materially.

A pilot does not authorize uninstalling the old apps. Full replacement requires M6 and every agreed parity item. Track costs separately for development, hosting/media/storage, messaging, mail, AI usage and ongoing dependency maintenance.

## 27 Priority development backlog

| Order | Epic | First implementation outcome |
| --- | --- | --- |
| 1 | Baseline and adoption | Pin installed versions, map all features, resolve code-use choices and prove editor/runtime compatibility |
| 2 | Installable foundation | ESAFE package, roles, navigation, schema, tests, configuration and staging |
| 3 | Project workspace | Project list/overview, task list/board, task drawer, comments, files, My Tasks and inbox |
| 4 | Execution planning | Templates, dependencies, schedules, capacity, timesheets and checklists |
| 5 | AI project builder | Structured plan preview, validation, editable tasks and atomic/idempotent creation |
| 6 | CRM and Helpdesk | Customer mapping, approved conversion, ticket/task linking and progress updates |
| 7 | Appointments and communications | Resource reservations, customer notifications, conversation inbox, bot flows and transfer |
| 8 | Collaboration workspace | Storage and sharing foundation, whiteboards and editor/service adoption |
| 9 | Management and scripts | Portfolio health, approvals, changes, automation and isolated Script Studio |
| 10 | Replacement release | Migration, parity reconciliation, training, restore drill and old-app independence |

## 28 Principal risks and decisions

| Risk or decision | Required action |
| --- | --- |
| Unknown installed customizations | Inventory actual commits, custom fields, scripts and source data before estimating migration |
| Source licensing and product distribution | Resolve incorporation/permission/reimplementation by module before adopting code |
| Suite runtime and editor complexity | Run build, collaboration, import/export and service spikes before committing to reuse |
| Conflicting DocTypes, routes or hooks | Namespace new records and rehearse coexistence or clean-target migration |
| Loss of source histories or files | Define conversion fidelity and reconcile before uninstall |
| Duplicate messages or competing ticket creation | Single inbound ownership, deduplication and paused bot during agent ownership |
| AI mistakes or unauthorized actions | Structured validation, source references, limited tools and explicit action policies |
| Schedule conflicts | Separate allocation warnings from transactional appointment reservations |
| Operating a much larger application | Modular ownership, service monitoring, release tests and funded maintenance |

## 29 Final release checklist

- The app installs on the documented ERPNext/Frappe version without the five replacement apps.
- Every feature in the signed-off source register is implemented, migrated and tested, or its revised behavior is explicitly accepted.
- Existing ERPNext projects/tasks retain identity and correct costing relationships.
- CRM handover and Helpdesk escalation work without duplicated work or incorrect public updates.
- Appointments prevent exclusive-resource conflicts and correctly manage reminders and cancellations.
- AI creates editable, grounded project plans and tasks through validated, permission-checked actions.
- Generated scripts pass the configured isolated test and publication process.
- Documents, boards, messages, files, permissions and accepted history survive migration.
- Mobile execution, customer portal and accessibility checks pass the agreed scenarios.
- Load, outage, upgrade, backup, restore and rollback rehearsals pass.
- Administrators receive setup guidance; users receive role-specific training and support procedures.
- Production cutover is followed by reconciliation and a monitored stabilization period.

The first development action is M0: inspect the actual installation and create the complete parity register, then settle the runtime and adoption decisions. Development proceeds against this specification without uninstalling the source apps prematurely.
