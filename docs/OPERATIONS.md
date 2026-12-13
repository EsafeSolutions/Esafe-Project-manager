# Scheduling, inspection and creative planning — ESAFE 0.3.0

Implemented on 11 December 2026. This is a development release for staging validation on Frappe/ERPNext 16. Existing CRM/Helpdesk handovers and the reviewed AI project planner remain available.

## Employee scheduling and workload

Open **Team schedule → Employees**. A Projects Manager or System Manager can create an employee resource, choose its company and optional system user, set an IANA timezone, working weekdays, working window, and daily capacity. Weekdays use Monday = 0 through Sunday = 6. Date overrides support holidays, leave and part-time days; zero hours means unavailable. Overrides are managed inside ESAFE. Automatic HRMS leave/holiday synchronization is not implemented. An optional Employee ID is checked against the installed Employee record, company and user; HRMS is not a required dependency.

Allocate a task to one or more employees using dated allocations. One active allocation per employee/task/day is allowed. Edit the existing allocation to change its hours or reschedule it; cancelled records remain visible. Allocations can exceed capacity and are highlighted on the calendar. They do not change ERPNext task dates, estimated effort or accountable ownership. Task dates may differ from a crew allocation date.

The schedule supports 7- and 28-day periods. Workload shows period totals, while the schedule highlights daily overload. Choosing a project shows tasks without allocations in the selected period. Busy totals include work on restricted projects in the resource's permitted company, without returning those project/task names or descriptions. Project/task filters affect visible cards, not busy totals.

For each employee, local day and task, workload counts **max(allocation hours, appointment hours)**. Appointments without a task add their duration. This avoids counting a site visit twice when it is already part of that task's allocation. Cancelled records do not consume capacity; completed appointments remain in historical totals. This measures planned workload, not actual timesheets, payroll or attendance.

## Appointments

Create a project-level or task-linked appointment, choose an employee, and enter local start/end times in that employee's timezone. Appointments must fit one working day and its working window. The server derives explicit UTC timestamps and rejects DST clock gaps and ambiguous clock times. No customer timezone conversion is implied.

Appointments reserve the employee exclusively. Adjacent appointments are allowed; overlaps are rejected, including overlaps on projects the requester cannot access. The error does not disclose the other booking. Resource row locks and current locking reads protect the overlap check on concurrent writes. Scheduled appointments can be rescheduled, completed or cancelled. Final records cannot be edited; cancellation releases the slot. Calendar capacity changes do not silently move or cancel existing bookings. Completing an unchanged booking remains possible after an employee becomes unavailable.

Public booking pages, multi-attendee meetings, email invites, video meeting generation and external calendar sync are outside this release.

## Checklists and private photo evidence

Create a project/task checklist from a manager-owned template or a blank list. Template copies receive new item identities, Pending results and empty notes. Record Pending/Pass/Fail/N/A results, notes and evidence. Required items cannot remain Pending on completion. Failed items need explanatory notes. Photo-required items need uploaded evidence unless marked N/A. Failed results can be finalized: completion means the inspection is recorded, not that every check passed. Completing a checklist does not complete a linked task or resolve a Helpdesk ticket.

New items must be saved before their photos can be uploaded. Photo endpoints accept decoded JPEG, PNG or WebP content up to 8 MB and 20 megapixels, rotate it, resize it to a maximum edge of 2000 pixels and re-encode JPEG without EXIF/GPS. Uploaded files are private attachments. Internal evidence metadata is immutable; photo-bearing items cannot be removed. Completed checklists are read-only. A manager can reopen with a reason, then edit in a subsequent save. Document revisions are tracked.

Production attachments are system-owned because Frappe's direct private-file handler permits the File owner to read it unconditionally. Checklist/board parent permissions therefore remain the access boundary when a member's project access is revoked. File validation rejects public/reparented/replaced planning attachments, and a File query hook scopes generic file lists. Photos are retained as evidence; routine attachment deletion is blocked. A future retention/export workflow is needed before production records should be purged.

Preview photos are resized in the browser and stored locally, not uploaded to a Frappe site. Storage limits produce a visible error. The preview is not an access-control or concurrent-database test.

## Planning boards, scripts and sheets

Projects and existing task drawers have **Planning boards** links. Boards can attach to a project or a task; cards can also tag tasks from the same project. Task filters include boards containing those task tags. A board has movable notes, plain-text script documents, editable planning tables, uploaded private images, and HTTPS media/reference cards. Drag the move handle or use its arrow keys; zoom and scroll the canvas. Positions can also be edited numerically.

YouTube and Vimeo URLs embed players; other HTTPS references open externally. No video file upload, video editing or provider account connection is included. External embeds contact their provider. Images use the same validated private uploader as checklist photos. Script documents support paragraphs and quick heading/bullet/scene insertions, with a word count. They are plain text rather than a Word-compatible rich document editor.

Planning tables support up to 50 rows and 12 columns. Cells accept text, numbers, arithmetic, parentheses and A1–L50 references. Supported range functions: SUM, AVERAGE, MIN and MAX. Example: `=SUM(B2:B4)` or `=B2*C2`. Calculation is local and deterministic; it does not execute JavaScript, external functions or network requests. Invalid formulas/cycles show errors. This is not a full Google Sheets implementation: charts, pivots, formatting, multiple sheets, import/export, formula interoperability and Google Sheets API synchronization remain future work.

**Save board** stores a complete version with an optimistic revision check. **Share board** copies a link; recipients need normal access to its project/company and any parent task. It does not grant access or create a public link. Concurrent live cursors, realtime merging, comments, drawing/connectors and Figma/Sketchboard fidelity are not implemented. Reload to see another member's saved version; stale saves are rejected. Unsaved board edits prompt before route navigation or page close.

## Social media content planning

**Social planner** supports Instagram, Facebook, LinkedIn, TikTok, YouTube and X records, grouped as Draft → Ready → Scheduled → Published, plus a publishing agenda. Posts carry a project, optional task, title, caption, script/shot list, creative-assets link, planned UTC publishing time and published permalink. Scheduled records require a time; Published records require a permalink. Use the linked task for ownership and delivery work.

Publishing is manual. The UI explicitly identifies this. No OAuth tokens, scheduled posting worker, social API calls, analytics, approval automation or automatic AI content generation are included in this slice. The existing AI planner still drafts project plans for review.

## Google Drive folder links

Projects and existing tasks each have a separately saved folder URL and **Open Drive folder** action. Only HTTPS `drive.google.com/drive/folders/<id>` and `/drive/u/<number>/folders/<id>` URLs are accepted. Saving requires the normal document write permission and a current revision. Drive retains its own access permissions; saving a URL neither shares the folder nor verifies it exists. Clearing the field removes the link. There is no OAuth, folder creation, Drive file browser or synchronization.

## Schema and deployment

New DocTypes: ESAFE Resource, ESAFE Availability (child), ESAFE Allocation, ESAFE Appointment, ESAFE Checklist, ESAFE Checklist Item (child), ESAFE Checklist Template, ESAFE Evidence (internal), ESAFE Board, ESAFE Social Post. Project/Task each receive `esafe_drive_url`. Resources enforce unique nonempty user and employee identities. Normal Project/Task/Company permissions and field-level read filters are retained. Custom DocType permissions and controller checks also protect Desk/REST writes. Roles alone never substitute for project/company access.

On the staging bench, install app Python dependencies, rebuild the frontend and run:

```bash
bench --site <staging-site> migrate
bench build --app esafe_project_manager
bench --site <staging-site> clear-cache
bench --site <staging-site> run-tests --app esafe_project_manager
```

No app migration, production installation, removal of existing apps, real Google/social connections or live ERPNext data changes were performed in the Windows development workspace. Do not uninstall the existing apps on the strength of this development slice. Certify native permissions, private-file downloads, SQL races, rollback, ERPNext controllers and backup/restore on the target bench first. See [verification](VERIFICATION.md).
