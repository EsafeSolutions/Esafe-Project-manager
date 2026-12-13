# ESAFE development slice verification

Verified on 11 December 2026 for ESAFE 0.3.0. This is a local development result, not production or Frappe compatibility certification.

Rechecked on 13 December 2026 after moving the installable app to the Git repository root at `C:\Files\Esafe-Project-manager`: production build, 25 frontend tests, 50 Python tests and all 13 DocType controller/schema checks passed. The outer Git history and original plan were preserved; the former nested app repository was backed up locally under the ignored `.codex-backups/` directory. Research clones and local dependencies are excluded from the staged app files. No live Frappe installation was performed.

## Automated checks

| Check | Result |
| --- | --- |
| Vue TypeScript checking and Vite production build | Passed; compiled assets included |
| Browser-side validation, handovers, operations, boards and formulas | 25 Vitest tests passed |
| Server planning, handover and operations rules and mocked-service behavior | 50 Python unittest tests passed |
| Python syntax, DocType controllers and schema field ordering | Passed for 43 Python files and 13 DocTypes |
| npm dependency audit | Zero reported vulnerabilities at verification time |
| Frappe integration tests | 14 tests included, not executed; no bench or database available |
| Live OpenAI request | Not executed; no configured Frappe provider credentials |

Python tests ran with an isolated, official Python 3.12 embeddable runtime in the ignored `.tools` directory. No global Python installation was changed.

Operations photo/timezone tests used official PyPI Pillow and tzdata wheels unpacked into ignored `.tools/vendor`. The app declares these dependencies for installation on the target bench.

## Scheduling, board and folder checks

- Created a QA employee calendar with a zero-hour override and verified it persisted.
- Booked a task-linked appointment in Asia/Colombo local time and verified its calendar entry.
- Tried an overlapping appointment and observed the conflict rejection without creating another booking.
- Allocated 10 hours against an 8-hour day and verified one employee was highlighted as overloaded. An overlapping 1-hour booking for the same task was not counted twice.
- Completed checklist results, observed rejection without a required photo, uploaded a synthetic inspection image through the actual file chooser, and completed the checklist. Its linked task status remained unchanged.
- Edited a board table, entered `=SUM(B2:B3)`, and observed the calculated result 10. Tagged its task and saved the board.
- Opened that board from its tagged task and verified the video reference created a YouTube embed. Playback itself was not tested.
- Uploaded a board reference image, moved a note using its keyboard handle, wrote a script document, copied the member-only board link, reloaded and verified saved content.
- Moved a social post to Scheduled with a publishing time and script, and verified it in the UTC publishing agenda. No social-platform publishing took place.
- Saved separate fictional Google Drive folder URLs on a project and task and verified the Open Drive folder action. The folders were not opened or connected to Google.
- Changed the task folder link and then saved the task successfully, verifying its revised timestamp was retained.
- Checked schedule and board/document layouts at 390 × 844. Canvas/table scrolling stays inside its container; no document-wide horizontal overflow was observed. Reset the viewport afterward.
- Browser console check at the end of the tested flows returned no warning/error entries.

Screenshots: [schedule](design/scheduling-desktop.jpg), [mobile schedule](design/scheduling-mobile.jpg), [checklist evidence](design/checklist-evidence-desktop.jpg), [planning board](design/planning-board-desktop.jpg), [mobile board/document](design/planning-board-mobile.jpg). The photos and QA records are fictional preview data saved in the browser.

Mocked server tests exercise native controller validation, company/task scope, write permissions, conflict rejection, file privacy checks and folder URL validation. They do not prove SQL transaction isolation, live private-file downloads or Frappe role inheritance. Real simultaneous connections, failed-upload rollback, access revocation, generic REST/File list permissions and installed Employee validation still require target-bench testing.

## Browser workflows

Used the built-in in-app browser through CUA and its supported locator/screenshot APIs. No external Playwright browser fallback was used.

- Created a sample project and verified its detail page.
- Added a task, assigned its accountable owner, and saved estimated hours.
- Reopened the task, marked it Done, and verified it appeared in the board's Done column with completion updated.
- Generated a clearly labelled template plan, introduced a circular dependency, and verified Create project became disabled with an explanatory error.
- Removed the offending task, edited a proposed task title, applied the corrected draft, and verified the resulting project contained five tasks in their sections.
- Verified Completed filtering and a search with no matches, then restored the all-project view.
- Checked mobile navigation, the planner form, and bounded horizontal table scrolling at 390×844. The document itself did not overflow horizontally.

Workflow tests used `127.0.0.1`; visual checks used the equivalent `localhost` origin for a fresh sample-data state. Both are local preview mode, not production ERPNext. Sample workflow records remain isolated in that browser origin's local storage.

## Visual comparison ledger

Reference: `design/projects-concept.png`. Latest desktop render: `design/projects-desktop.jpg`. Mobile planner: `design/planner-mobile.jpg`.

The concept and final desktop screenshot were both inspected using `view_image`. The desktop viewport was set to the concept's native 1536×1024 dimensions; mobile was checked at 390×844. Temporary browser viewport overrides were reset after testing.

| Comparison | Evidence and action |
| --- | --- |
| Shell and layout | Preserved the pale sidebar, white main region, breadcrumb/search header, heading/actions, tabs, open stats, project table and AI banner |
| Palette | Retained white, cool gray and violet tokens rather than changing the background temperature |
| Typography | Increased desktop project titles, customer subtitles, status/date text and heading size after comparison with the reference |
| Search and alignment | Fixed the search label inheriting a column layout; moved the working project search into the header |
| Spacing and containers | Removed excess space above the table; retained horizontal rules and the single restrained AI banner |
| Icons and assets | Consistent Lucide outline icons and ESAFE initial mark; no bitmap screenshot is used as working UI |
| Responsive behavior | Sidebar becomes mobile navigation, planner stacks vertically, and wide tables scroll inside their container |

The implementation was visually checked against the reference for layout, typography, palette, spacing, icons and responsive behavior. It preserves the design direction; this is not a claim of independent agency approval or pixel-perfect equivalence.

Above-the-fold copy comparison: the brand, navigation, heading, subtitle, project filters and creation actions are retained. Intentional functional differences are scoped task statistics (My open tasks and Mine due in 7 days), current sample dates and computed progress/counts, shortened project/customer search wording, an E initial in the mark, and a directional arrow on the AI action. They replace illustrative concept content with working application behavior.

## Server verification still required

Install on a disposable ERPNext 16 bench and run the included integration tests before deployment. Verify exact patch compatibility, Company/User restrictions, native ToDo behavior, custom-field migration, authenticated route rendering, CSRF rejection, duplicate concurrent Apply, HTTP rollback after an injected task-creation failure, and real AI refusal/timeout/schema handling. Preserve existing apps and production records while this work is completed.

## CRM integration checks

- Converted the fictional Contract signed deal, whose status classification is Won, after explicit review. The button was disabled before confirmation.
- Opened the new project and verified its CRM source link.
- Verified an ongoing deal has an eligibility explanation and no conversion form.
- Automated tests cover repeated/concurrent preview clicks, stale revisions, explicit customer selection, source write/target create restrictions and customer/company mismatches.
- Mocked-service tests cover a source rename followed by reuse of its original name, ensuring distinct sources do not inherit one another's targets. They also reject using CRM's remote ERPNext customer IDs as local mappings.

## Helpdesk integration checks

- Converted the fictional recording-gap ticket into a task in a matching customer project, with accountable owner and effort.
- Opened the task through its handover deep link and verified the source link in the drawer.
- Completed the task and verified the handover showed Task Completed while its ticket remained Open.
- Verified a closed ticket has a reopen explanation and no Create linked task button.
- Fixed and retested a drawer reopening after Save when the route contained a task deep link. Save now closes the drawer and removes the consumed task query.
- Automated tests cover retry identity, merged/resolved tickets, destination project state, restricted/missing target details, private customer fields, source preservation, and live linked task status.

## Integration UI checks

The added views extend the existing white/cool-gray/violet component system. No new visual redesign was introduced. Built-in browser checks at 1536×1024 and 390×844 covered the source table, review form, confirmation, linked result and task drawer. A mobile grid minimum-width issue was fixed; the final page content width was 375px at a 390px viewport, with the table scrolling inside its wrapper.

Screenshots: `design/integration-review-desktop.jpg`, `design/integrations-desktop.jpg`, and `design/integrations-mobile.jpg`. The final desktop and mobile screenshots were inspected. Native CRM/Helpdesk SPA toolbars are not modified; standard Frappe Desk handover buttons and actual app permissions remain to be checked on the bench. Source-row locking, unique source-pair migration, native renames and HTTP failure rollback need real database verification. No live sales, support or customer record was accessed or changed during these preview checks.
