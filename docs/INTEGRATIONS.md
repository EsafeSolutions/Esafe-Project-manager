# CRM and Helpdesk handovers

ESAFE 0.2.0 adds reviewed same-site handovers. Frappe CRM owns the sales process; Helpdesk owns customer support and SLA. ESAFE creates delivery records and maintains an immutable source-to-target audit link. It does not write source records, publish comments, send customer messages or automatically change statuses.

## Setup and upgrade

1. Use a disposable ERPNext 16 staging site. Install compatible CRM and/or Helpdesk v16 branches on that same site. Either connector may be absent without breaking ESAFE.
2. Update ESAFE source and rebuild its frontend with `npm ci` and `npm run build` in `frontend`.
3. Run `bench --site <test-site> migrate`, `bench build --app esafe_project_manager`, and clear the site's cache. Migration creates the new ESAFE Handover DocType. Restart services using the hosting platform's normal deployment process.
4. Give the converting user an ESAFE Projects role, source read/write access, destination create rights, company access, and read access to the relevant customer records. A support escalation also requires write access to its destination project.
5. Open `/esafe#/integrations`, verify connector availability and test with staging records.

The app does not grant Sales, Helpdesk, Company or Project access implicitly. A Projects role alone does not grant access to deals/tickets. It does not enable ERPNext's native CRM/customer synchronization or alter its settings automatically.

## Deal to project

Select a deal, review the project name, company, customer, dates and delivery scope, then explicitly confirm conversion. The server reads the current CRM Deal Status classification and permits new conversion only when `type` is `Won`; a custom label such as Contract signed therefore works. The literal status label is not the eligibility rule.

Where CRM's same-site ERPNext integration is enabled, use its `erpnext_customer` mapping. The legacy Customer `crm_deal` mapping is also recognized when that field exists. Multiple mapped customers stop conversion for reconciliation. Mapped customers must be readable and cannot be overridden during conversion. Without a mapping, explicitly select an existing ERPNext customer. There is no fuzzy organization-name matching and no automatic customer creation.

The created Project retains normal ERPNext validation. Customer and Company access are checked before insertion. No financial documents, prices, private notes, contact conversations or attachments are copied. Only the reviewed delivery scope is stored in the new project. Reopening or losing the deal later does not cancel its project.

If CRM's native ERPNext connection points to a different site, its customer IDs and legacy link lookup are not treated as local mappings. Select an existing local ERPNext customer explicitly. This does not enable remote-site synchronization.

## Ticket to task

Select an active, unmerged ticket and an open delivery project, then review title, owner, priority, effort, dates and scope. Helpdesk statuses use the authoritative HD Ticket Status `category`: Open and Paused are eligible; Resolved requires reopening in Helpdesk. A merged ticket must be handled from its surviving ticket rather than duplicated.

When the HD Customer has an `erpnext_customer` mapping, that customer must match the project's Customer. If a ticket has an HD Customer but lacks an ERPNext mapping, the selected project must have an ERPNext customer and the user explicitly confirms the association in the review. Fix source mappings in Helpdesk where possible. No source customer is guessed from names.

The task always starts Open, even if a client submits another state. Native assignment and task permission checks still apply. Ticket status, modified timestamp, SLA deadlines, response/resolution fields and customer communication remain untouched. Completing the linked task changes its live delivery status in ESAFE's handover view, not its ticket state.

## Idempotency and audit

Conversion locks the source row with `for_update=True`, checks source write permission, and looks up its DocType/name pair before creating work. Concurrent requests for the same source serialize on that row. Migration adds a unique database constraint on `source_doctype, source_name` as a second integrity control. Each ledger row has its own generated name and retains an immutable SHA-256 fingerprint of the source name at creation for audit.

The source reference is a Frappe Dynamic Link, so a native source rename can update it while retaining the same handover. A newly created source reusing an old name is a different pair and can receive its own target; lookup never identifies a target by its historical fingerprint alone. Verify native renames on the target bench. Merging two already-linked source records can require deliberate link reconciliation instead of bypassing the uniqueness constraint.

The same successful POST transaction creates both the normal ERPNext target and its ledger entry. The service never commits explicitly. Frappe's request transaction commits success and rolls back errors. If a ledger write or a target validation fails, the request must roll back all target writes. This needs verification on the real staging bench, including any other installed apps' hooks.

After a successful conversion, a retry returns the existing readable target even if the source has since changed state. Restricted or missing targets produce a generic unavailable result, not their IDs, names or a duplicate replacement. Reconciliation is an administrator's deliberate action.

ESAFE Handover has no ordinary role permissions for generic list/create/write/delete. Only the conversion service inserts it after concrete source and destination checks; that narrowly scoped ledger insert uses `ignore_permissions=True`. Target insertion never bypasses its normal permissions. Generic ledger access remains unavailable to Projects users. Built-in Administrator access and privileged server code are outside this application-level restriction.

## Access and UI

Source lists are permission-filtered and paginated in batches of 25. Each row is checked again against record permissions. Review details apply Frappe field-level read permissions and masking before returning source content. Restricted source customer fields disable conversion rather than exposing a mapping through a suggestion.

Projects and task drawers show links only if the user can read the source, target and delivery company. Ticket/task status is read live when the panel refreshes. No internal Helpdesk note or push notification is written by this release. If a task is moved through ERPNext Desk, the ledger retains its historical project; the linked target is resolved with its current project access checks.

The ESAFE Integrations route supports `kind=deal|ticket&source=<record-name>` deep links. Standard **Frappe Desk** CRM Deal and HD Ticket forms receive an ESAFE handover button. These `doctype_js` hooks do not modify the separate CRM or Helpdesk Vue application's native toolbars; use ESAFE's hub when working in those applications.

## API endpoints

All endpoints are under `/api/method/esafe_project_manager.integrations.` and require an authenticated ESAFE Projects user. Mutations require POST and the normal Frappe CSRF protections.

| Method | Purpose |
| --- | --- |
| `capabilities` | Installed-app, read-access and schema checks |
| `sources(kind, offset)` | Paginated accessible source list |
| `source_detail(kind, name)` | Revision, eligibility, safe reviewed content, customer suggestion and existing link |
| `convert_deal(name, modified, data, approved)` | Create or return the source's primary project |
| `convert_ticket(name, modified, project, data, approved)` | Create or return the source's primary task |
| `target_links(target_type, name)` | Permission-aware source links for Project or Task |

`approved` is an explicit boolean; stale source revisions require reloading and re-reviewing. Unknown source types are rejected. Project and Task input fields reuse the existing allowlisted ESAFE API validation.

## Tests and remaining verification

Run `python tests/run_tests.py` for pure domain and mocked-service tests, and `npm test` in `frontend` for browser adapter tests. These cover eligibility, customer mismatch, access boundaries, retry identity, source preservation and live linked progress. The service tests run the actual integration service against a small in-memory Frappe boundary; they do not certify a real database, HTTP transaction rollback or Frappe permissions.

Run `bench --site <test-site> run-tests --app esafe_project_manager` with ERPNext test data. The handover suite uses a won CRM deal and an active Helpdesk ticket when available; missing apps/fixtures cause those cases to skip. Use an existing Company and Customer on the disposable site. It does not create or send source customer messages. Verify skip counts before accepting a test run.

Before production, run two simultaneous authenticated POSTs for one source and confirm one target/ledger, test restricted Company and Helpdesk agent/team access, inject a ledger failure and verify HTTP rollback, check stale revisions, and verify that source SLA/timestamps/messages remain unchanged. Exact app patch compatibility and native Desk buttons must be certified there.

## Supported scope

Same-site v16 integration only. This release provides one primary project per deal and one primary task per ticket. Automatic conversion on stage changes, remote credentials/webhooks, source writeback, existing-target reconciliation, project-template selection during handover, and multiple task/project handovers are later work. AI project planning remains available separately.

Schema references: [CRM Deal](https://github.com/frappe/crm/blob/version-16/crm/fcrm/doctype/crm_deal/crm_deal.json), [CRM Deal Status](https://github.com/frappe/crm/blob/version-16/crm/fcrm/doctype/crm_deal_status/crm_deal_status.json), [CRM ERPNext mapping](https://github.com/frappe/crm/blob/version-16/crm/fcrm/doctype/erpnext_crm_settings/erpnext_crm_settings.py), [HD Ticket](https://github.com/frappe/helpdesk/blob/version-16/helpdesk/helpdesk/doctype/hd_ticket/hd_ticket.json), [HD Customer](https://github.com/frappe/helpdesk/blob/version-16/helpdesk/helpdesk/doctype/hd_customer/hd_customer.json), [HD Ticket Status](https://github.com/frappe/helpdesk/blob/version-16/helpdesk/helpdesk/doctype/hd_ticket_status/hd_ticket_status.json).
