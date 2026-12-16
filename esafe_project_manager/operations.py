"""Employee calendars, delivery operations and creative planning.

Document controllers use the same checks as RPCs, including native Desk/REST writes.
Resource row locks serialize booking checks; normal project/task permissions apply.
"""
from datetime import date, datetime, timedelta
import json
import re
import uuid
from urllib.parse import urlparse

import frappe
from esafe_project_manager.api import require_access, _payload, _read, _company, _plain
from esafe_project_manager import operations_rules as rules

KINDS = {"resource": "ESAFE Resource", "allocation": "ESAFE Allocation",
         "appointment": "ESAFE Appointment", "checklist": "ESAFE Checklist",
         "template": "ESAFE Checklist Template", "board": "ESAFE Board",
         "post": "ESAFE Social Post"}
FIELDS = {
    "resource": "display_name company user employee_id department enabled timezone daily_hours working_days work_start work_end exceptions",
    "allocation": "project task resource allocation_date hours status notes",
    "appointment": "project task resource title start_local end_local status notes",
    "checklist": "project task title status items reopen_reason",
    "template": "company title items",
    "board": "project task title canvas",
    "post": "project task title platform status publish_at caption script asset_url published_url",
}
MANAGERS = {"Projects Manager", "System Manager"}


def _manager(user=None):
    return bool(set(frappe.get_roles(user)) & MANAGERS)


def _lock(doctype, name):
    # All table names here come from the closed KINDS mapping.
    frappe.db.sql(f"select name from `tab{doctype}` where name=%s for update", name)


def _read_locked(doctype, name):
    doc = frappe.get_doc(doctype, name, for_update=True)
    doc.check_permission("read")
    return doc


def _scope(doc, write=False, user=None):
    user = user or frappe.session.user
    if user == "Guest" or not set(frappe.get_roles(user)) & (MANAGERS | {"Projects User"}):
        return False
    company = doc.get("company")
    if company and not frappe.get_list("Company", filters={"name": company}, pluck="name", user=user, limit_page_length=1):
        return False
    if doc.doctype in {"ESAFE Resource", "ESAFE Checklist Template"}:
        return not write or _manager(user)
    project = doc.get("project")
    if project:
        if not frappe.has_permission("Project", "write" if write else "read", doc=project, user=user):
            return False
        if doc.get("task") and not frappe.has_permission("Task", "read", doc=doc.task, user=user):
            return False
    return bool(project)


def record_permission(doc, user=None, permission_type=None, ptype=None):
    kind = permission_type or ptype or "read"
    if kind == "create":
        # Blank new documents are subsequently checked by validate_record.
        return bool(set(frappe.get_roles(user)) & (MANAGERS | {"Projects User"}))
    return _scope(doc, kind not in {"read", "select", "report", "print", "email"}, user)


def record_query(user=None, doctype=None):
    user = user or frappe.session.user
    table = doctype or "ESAFE Checklist"
    companies = frappe.get_list("Company", pluck="name", user=user, limit_page_length=0)
    def sql_in(values):
        return "(" + ",".join(frappe.db.escape(v) for v in values) + ")" if values else "(NULL)"
    condition = f"`tab{table}`.company in {sql_in(companies)}"
    if table not in {"ESAFE Resource", "ESAFE Checklist Template"}:
        projects = frappe.get_list("Project", pluck="name", user=user, limit_page_length=0)
        tasks = frappe.get_list("Task", pluck="name", user=user, limit_page_length=0)
        condition += f" and `tab{table}`.project in {sql_in(projects)} and (coalesce(`tab{table}`.task,'')='' or `tab{table}`.task in {sql_in(tasks)})"
    return condition


def resource_query(user=None, **kwargs):
    return record_query(user, KINDS["resource"])


def allocation_query(user=None, **kwargs):
    return record_query(user, KINDS["allocation"])


def appointment_query(user=None, **kwargs):
    return record_query(user, KINDS["appointment"])


def checklist_query(user=None, **kwargs):
    return record_query(user, KINDS["checklist"])


def template_query(user=None, **kwargs):
    return record_query(user, KINDS["template"])


def board_query(user=None, **kwargs):
    return record_query(user, KINDS["board"])


def post_query(user=None, **kwargs):
    return record_query(user, KINDS["post"])



def _require_scope(doc, write=False):
    if not _scope(doc, write):
        frappe.throw("This record is outside your permitted project or company.", frappe.PermissionError)


def _related(doc):
    project = _read("Project", doc.project)
    project.check_permission("write")
    doc.company = _company(project.company)
    if doc.get("task"):
        task = _read("Task", doc.task)
        if task.project != doc.project:
            frappe.throw("The linked task must belong to this project.")
    return project


def _text(value, maximum=200, required=False):
    value = _plain(value).strip()
    if (required and not value) or len(value) > maximum:
        raise ValueError(f"Enter text of up to {maximum} characters.")
    return value


def safe_url(value, drive=False):
    value = (value or "").strip()
    if not value:
        return ""
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or len(value) > 2000:
        raise ValueError("Use a valid HTTPS link.")
    import re
    if drive and (parsed.hostname != "drive.google.com" or not re.match(r"^/drive/(?:u/\d+/)?folders/[^/]+/?$", parsed.path)):
        raise ValueError("Use a Google Drive folder link (drive.google.com/drive/folders/…).")
    return value


def validate_drive_field(doc, method=None):
    previous = doc.get_doc_before_save()
    if doc.get("esafe_drive_url") and (not previous or previous.get("esafe_drive_url") != doc.esafe_drive_url):
        try:
            doc.esafe_drive_url = safe_url(doc.esafe_drive_url, drive=True)
        except ValueError as exc:
            frappe.throw(str(exc))


def _file_parent(doc):
    if doc.get("attached_to_doctype") in {"ESAFE Checklist", "ESAFE Board"} and doc.get("attached_to_name"):
        return frappe.get_doc(doc.attached_to_doctype, doc.attached_to_name)


def protected_file_permission(doc, user=None, permission_type=None, ptype=None, **kwargs):
    parent = _file_parent(doc)
    if not parent:
        return True  # Native File permissions still apply.
    kind = permission_type or ptype or "read"
    return kind in {"read", "select"} and bool(doc.is_private) and _scope(parent, user=user)


def validate_file(doc, method=None):
    previous = doc.get_doc_before_save()
    parent = _file_parent(previous) if previous else _file_parent(doc)
    if parent:
        if not previous and not frappe.flags.get("esafe_photo_upload"):
            frappe.throw("Upload planning photos through ESAFE's photo uploader.")
        if not doc.is_private:
            frappe.throw("Board and checklist photos must remain private.")
        _require_scope(parent, True)
        if previous and any(doc.get(f) != previous.get(f) for f in ("attached_to_doctype", "attached_to_name", "file_url", "content_hash", "is_private")):
            frappe.throw("Planning attachments cannot be moved, replaced, or made public.")


def protect_file_delete(doc, method=None):
    if _file_parent(doc):
        frappe.throw("Planning photos are retained as project evidence.")


def protected_file_query(user=None, **kwargs):
    clauses=[]
    for doctype in ("ESAFE Board", "ESAFE Checklist"):
        if not frappe.db.exists("DocType",doctype):
            continue
        names=frappe.get_list(doctype, pluck="name", user=user or frappe.session.user, limit_page_length=0)
        values=",".join(frappe.db.escape(n) for n in names) or "NULL"
        clauses.append(f"(`tabFile`.attached_to_doctype={frappe.db.escape(doctype)} and `tabFile`.attached_to_name in ({values}))")
    return "(coalesce(`tabFile`.attached_to_doctype,'') not in ('ESAFE Board','ESAFE Checklist') or " + (" or ".join(clauses) or "1=0") + ")"


def validate_canvas(canvas, board=None):
    data = json.loads(canvas) if isinstance(canvas, str) else canvas
    if not isinstance(data, dict) or set(data) != {"cards"} or not isinstance(data["cards"], list) or len(data["cards"]) > 100:
        raise ValueError("A board supports up to 100 cards.")
    ids = set()
    for card in data["cards"]:
        if not isinstance(card, dict) or card.get("type") not in {"note", "document", "table", "media", "image", "activity", "event", "gateway", "annotation", "comment", "point", "line", "arrow", "task"}:
            raise ValueError("Unsupported board card.")
        ident = _text(card.get("id"), 80, True)
        if ident in ids:
            raise ValueError("Board card IDs must be unique.")
        ids.add(ident)
        card["title"] = _text(card.get("title"), 200)
        card["text"] = _text(card.get("text"), 30000)
        for coordinate in ("x", "y"):
            card[coordinate] = rules.hours(card.get(coordinate, 0), 10000)
        for dimension in ("width", "height"):
            if dimension in card:
                card[dimension] = max(40, rules.hours(card[dimension], 2000))
        if card.get("color") and (not isinstance(card["color"], str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", card["color"])):
            raise ValueError("Invalid object color.")
        for endpoint in ("from", "to"):
            if endpoint in card:
                card[endpoint] = _text(card[endpoint], 80)
        if card["type"] == "task" and not card.get("task"):
            raise ValueError("Task cards must link to a project task.")
        if card.get("task"):
            task = _read("Task", card["task"])
            if not board or task.project != board.project:
                raise ValueError("Tagged tasks must belong to the board's project.")
        if card["type"] == "media":
            card["url"] = safe_url(card.get("url"))
        if card["type"] == "image":
            file = _read("File", card.get("file"))
            if not board or file.attached_to_doctype != "ESAFE Board" or file.attached_to_name != board.name or not file.is_private:
                raise ValueError("Upload board images through this board.")
            card["url"] = file.file_url
        if card["type"] == "table":
            rows = card.get("rows")
            if not isinstance(rows, list) or not 1 <= len(rows) <= 50 or any(not isinstance(r, list) or not 1 <= len(r) <= 12 for r in rows):
                raise ValueError("Tables support 1–50 rows and 1–12 columns.")
            if len({len(r) for r in rows}) != 1:
                raise ValueError("Table rows must have the same number of columns.")
            card["rows"] = [[_text(cell, 1000) for cell in row] for row in rows]
    for card in data["cards"]:
        for endpoint in ("from", "to"):
            if card.get(endpoint) and not any(c["id"] == card[endpoint] and c["type"] not in {"line", "arrow"} for c in data["cards"]):
                raise ValueError("Connector endpoints must reference board objects.")
    if len(json.dumps(data)) > 300000:
        raise ValueError("Board content is too large.")
    return data


def validate_record(doc):
    require_access()
    previous = doc.get_doc_before_save()
    try:
        if doc.doctype in {"ESAFE Resource", "ESAFE Checklist Template"}:
            _company(doc.company)
            if not _manager():
                frappe.throw("A Projects Manager role is required.", frappe.PermissionError)
        else:
            _related(doc)
        _require_scope(doc, True)
        if previous and doc.get("project") != previous.get("project"):
            raise ValueError("The parent project cannot be changed. Create another record.")
        if doc.doctype == "ESAFE Resource":
            doc.display_name = _text(doc.display_name, 140, True)
            rules.calendar(doc.as_dict())
            # Identity is stable after use; calendar changes are explicit and audited.
            _lock("ESAFE Resource", doc.name)
            for field in ("company", "user", "employee_id", "timezone"):
                if previous and previous.get(field) != doc.get(field) and (frappe.db.exists("ESAFE Allocation", {"resource": doc.name}) or frappe.db.exists("ESAFE Appointment", {"resource": doc.name})):
                    raise ValueError("Identity and timezone cannot change after scheduling.")
            if doc.user:
                user = _read("User", doc.user)
                if not user.enabled or user.user_type != "System User":
                    raise ValueError("Choose an enabled system user.")
            if doc.employee_id:
                if not frappe.db.exists("DocType", "Employee"):
                    raise ValueError("Employee records are unavailable on this site. Leave Employee ID empty.")
                employee = _read("Employee", doc.employee_id)
                if employee.company != doc.company or (employee.user_id and employee.user_id != doc.user):
                    raise ValueError("Employee company and user must match the resource.")
            doc.user = doc.user or None
            doc.employee_id = doc.employee_id or None
        elif doc.doctype in {"ESAFE Allocation", "ESAFE Appointment"}:
            if previous and previous.status in {"Cancelled", "Completed"}:
                raise ValueError("Final records are immutable. Create a new booking or allocation.")
            # Lock both calendars on a move, in a stable order to prevent deadlocks.
            for name in sorted({doc.resource, previous.resource if previous else doc.resource}):
                _lock("ESAFE Resource", name)
            resource = _read_locked("ESAFE Resource", doc.resource)
            if resource.company != doc.company:
                raise ValueError("Employee and project must belong to the same company.")
            if doc.doctype == "ESAFE Allocation":
                if not doc.task:
                    raise ValueError("Link an allocation to a task.")
                if doc.status not in {"Planned", "Cancelled"}:
                    raise ValueError("Invalid allocation status.")
                doc.hours = rules.hours(doc.hours)
                if doc.hours <= 0:
                    raise ValueError("Planned hours must be greater than zero.")
                if doc.status != "Cancelled" and rules.capacity(resource.as_dict(), doc.allocation_date) <= 0:
                    raise ValueError("This employee is unavailable on that date. Add a calendar override first.")
                duplicate = frappe.db.sql("""select name from `tabESAFE Allocation`
                    where resource=%s and task=%s and allocation_date=%s and status='Planned'
                    and name!=%s limit 1 for update""", (doc.resource, doc.task, doc.allocation_date, doc.name or ""))
                if duplicate and doc.status != "Cancelled":
                    raise ValueError("Edit the existing allocation for this employee, task and day.")
            else:
                if doc.status not in {"Scheduled", "Completed", "Cancelled"}:
                    raise ValueError("Invalid appointment status.")
                doc.title = _text(doc.title, 200, True)
                doc.timezone = resource.timezone
                if doc.status != "Cancelled":
                    finishing = previous and doc.status == "Completed" and all(doc.get(f) == previous.get(f) for f in ("resource", "start_local", "end_local"))
                    if finishing:
                        doc.start_utc, doc.end_utc = previous.start_utc, previous.end_utc
                    else:
                        doc.start_utc, doc.end_utc = rules.booking(resource.as_dict(), doc.start_local, doc.end_local)
                    conflict = frappe.db.sql("""select name from `tabESAFE Appointment`
                        where resource=%s and status!='Cancelled' and start_utc<%s and end_utc>%s
                        and name!=%s limit 1 for update""", (doc.resource, doc.end_utc, doc.start_utc, doc.name or ""))
                    if conflict:
                        raise ValueError("This employee already has an appointment in that time. Choose another slot.")
        elif doc.doctype in {"ESAFE Checklist", "ESAFE Checklist Template"}:
            doc.title = _text(doc.title, 200, True)
            for row in doc.items:
                row.result = row.result or "Pending"
                if not row.item_key:
                    row.item_key = str(uuid.uuid4())
                row.label = _text(row.label, 200, True)
                row.notes = _text(row.notes, 4000)
            evidence = []
            if doc.doctype == "ESAFE Checklist":
                _lock(doc.doctype, doc.name)
                evidence = [r[0] for r in frappe.db.sql("select item_key from `tabESAFE Evidence` where checklist=%s for update", doc.name)] if not doc.is_new() else []
                if doc.status not in {"Draft", "In progress", "Completed"}:
                    raise ValueError("Invalid checklist status.")
                if previous and previous.status == "Completed":
                    if not _manager() or doc.status != "In progress" or not doc.reopen_reason:
                        raise ValueError("A manager must reopen this checklist with a reason before editing.")
                    old_items = [{k: x.get(k) for k in ("item_key", "label", "category", "required", "photo_required", "result", "notes")} for x in previous.items]
                    new_items = [{k: x.get(k) for k in ("item_key", "label", "category", "required", "photo_required", "result", "notes")} for x in doc.items]
                    if old_items != new_items or previous.task != doc.task or previous.title != doc.title:
                        raise ValueError("Reopen first, then edit checklist content.")
            rules.checklist_items([x.as_dict() for x in doc.items], doc.get("status") == "Completed", evidence)
        elif doc.doctype == "ESAFE Board":
            doc.title = _text(doc.title, 200, True)
            doc.canvas = json.dumps(validate_canvas(doc.canvas, doc))
        elif doc.doctype == "ESAFE Social Post":
            doc.title = _text(doc.title, 200, True)
            if doc.platform not in {"Instagram", "Facebook", "LinkedIn", "TikTok", "YouTube", "X", "Google Business"} or doc.status not in {"Draft", "Ready", "Scheduled", "Published"}:
                raise ValueError("Invalid channel or publishing status.")
            doc.caption, doc.script = _text(doc.caption, 10000), _text(doc.script, 30000)
            doc.asset_url, doc.published_url = safe_url(doc.asset_url), safe_url(doc.published_url)
            if doc.status == "Scheduled" and not doc.publish_at:
                raise ValueError("Set a planned publishing time. Publishing is performed manually.")
            if doc.status == "Published" and not doc.published_url:
                raise ValueError("Add the published post's link.")
    except (ValueError, TypeError, KeyError) as exc:
        frappe.throw(str(exc))


def _serialize(doc):
    _require_scope(doc)
    safe = frappe.get_doc(doc.as_dict())
    safe.apply_fieldlevel_read_permissions()
    row = safe.as_dict()
    if doc.get("task"):
        task = frappe.get_doc(_read("Task", doc.task).as_dict())
        task.apply_fieldlevel_read_permissions()
        row["task_title"] = _plain(task.get("subject"))
    row["can_write"] = bool(doc.has_permission("write") and _scope(doc, True))
    if doc.doctype == "ESAFE Board":
        row["canvas"] = json.loads(row.get("canvas") or '{"cards":[]}')
        for card in row["canvas"]["cards"]:
            if card.get("task") and not frappe.has_permission("Task", "read", doc=card["task"]):
                card["task"] = ""
    return row


@frappe.whitelist()
def list_records(kind, project=None, task=None, start=None, end=None, company=None):
    require_access()
    if kind not in KINDS:
        frappe.throw("Unknown record type.")
    filters = {}
    if project and kind not in {"resource", "template"}:
        _read("Project", project)
        filters["project"] = project
    if task and kind not in {"resource", "template"}:
        _read("Task", task)
        if kind != "board":
            filters["task"] = task
    if kind in {"allocation", "appointment"}:
        start = start or str(date.today())
        end = end or str(date.fromisoformat(start) + timedelta(days=6))
        if not 0 <= (date.fromisoformat(end) - date.fromisoformat(start)).days <= 92:
            frappe.throw("Choose a date range of up to 93 days.")
        filters["allocation_date" if kind == "allocation" else "start_local"] = ["between", [start, end if kind == "allocation" else end + "T23:59"]]
    names = frappe.get_list(KINDS[kind], filters=filters, pluck="name", order_by="modified desc", limit_page_length=501)
    if len(names) > 500:
        frappe.throw("Too many records. Narrow the project or date filter.")
    rows = [_serialize(_read(KINDS[kind], name)) for name in names]
    if kind == "board" and task:
        rows = [r for r in rows if r.get("task") == task or any(c.get("task") == task for c in r["canvas"]["cards"])]
    return rows


@frappe.whitelist()
def get_record(kind, name):
    require_access()
    if kind not in KINDS:
        frappe.throw("Unknown record type.")
    return _serialize(_read(KINDS[kind], name))


@frappe.whitelist(methods=["POST"])
def save_record(kind, data, name=None, modified=None):
    require_access()
    if kind not in KINDS:
        frappe.throw("Unknown record type.")
    data = _payload(data)
    doc = _read_locked(KINDS[kind], name) if name else frappe.new_doc(KINDS[kind])
    if name:
        doc.check_permission("write")
        if str(doc.modified) != str(modified):
            frappe.throw("This record changed. Reload before saving.", frappe.TimestampMismatchError)
    for field in FIELDS[kind].split():
        if field in data:
            doc.set(field, data[field])
    if kind == "board" and isinstance(doc.canvas, dict):
        doc.canvas = json.dumps(doc.canvas)
    if not name:
        doc.insert()
    else:
        doc.save()
    return _serialize(doc)


@frappe.whitelist()
def evidence(checklist):
    require_access()
    _require_scope(_read("ESAFE Checklist", checklist))
    rows = frappe.get_all("ESAFE Evidence", filters={"checklist": checklist}, fields=["name", "item_key", "file", "caption", "creation"], order_by="creation asc", limit_page_length=1000)
    for row in rows:
        file = _read("File", row.file)
        if file.attached_to_doctype != "ESAFE Checklist" or file.attached_to_name != checklist or not file.is_private:
            frappe.throw("Evidence attachment has changed. Contact a project manager.")
        row["url"] = file.file_url
    return rows


@frappe.whitelist(methods=["POST"])
def upload_photo(kind, name, item_key=None, request_key=None, caption=None):
    require_access()
    if kind not in {"checklist", "board"}:
        frappe.throw("Photos can be attached only to a board or checklist.")
    _lock(KINDS[kind], name)
    doc = _read_locked(KINDS[kind], name)
    doc.check_permission("write")
    _require_scope(doc, True)
    if kind == "checklist":
        if doc.status == "Completed" or item_key not in {x.item_key for x in doc.items}:
            frappe.throw("Choose an item on an editable checklist.")
        if not request_key or len(request_key) > 100:
            frappe.throw("An upload request identity is required.")
        existing = frappe.db.get_value("ESAFE Evidence", {"request_key": request_key}, ["checklist", "item_key", "file"], as_dict=True)
        if existing:
            if existing.checklist != name or existing.item_key != item_key:
                frappe.throw("Upload identity is already in use.")
            file = _read("File", existing.file)
            return {"file": file.name, "url": file.file_url}
    upload = frappe.request.files.get("file")
    if not upload:
        frappe.throw("Choose a photo.")
    try:
        content = rules.clean_photo(upload.stream.read(8 * 1024 * 1024 + 1))
    except ValueError as exc:
        frappe.throw(str(exc))
    from frappe.utils.file_manager import save_file
    old_flag = frappe.flags.get("esafe_photo_upload")
    frappe.flags.esafe_photo_upload = True
    try:
        file = save_file(f"evidence-{uuid.uuid4().hex}.jpg", content, doc.doctype, doc.name, is_private=1)
        # Frappe's direct private-file handler allows the File owner unconditionally.
        # A system-owned attachment makes project permissions apply after access revocation.
        frappe.db.set_value("File", file.name, "owner", "Administrator", update_modified=False)
    finally:
        frappe.flags.esafe_photo_upload = old_flag
    if kind == "checklist":
        # Scoped internal metadata; never accept an arbitrary existing file URL.
        frappe.get_doc({"doctype": "ESAFE Evidence", "checklist": name, "item_key": item_key, "file": file.name, "caption": _text(caption, 500), "request_key": request_key}).insert(ignore_permissions=True)
    return {"file": file.name, "url": file.file_url}


@frappe.whitelist()
def drive_link(doctype, name):
    require_access()
    if doctype not in {"Project", "Task"}:
        frappe.throw("Choose a project or task.")
    doc = _read(doctype, name)
    if doctype == "Project":
        _company(doc.company)
    elif doc.get("project"):
        _company(_read("Project", doc.project).company)
    safe = frappe.get_doc(doc.as_dict())
    safe.apply_fieldlevel_read_permissions()
    return {"url": safe.get("esafe_drive_url") or "", "modified": doc.modified, "can_write": doc.has_permission("write")}


@frappe.whitelist(methods=["POST"])
def set_drive_link(doctype, name, url, modified):
    require_access()
    if doctype not in {"Project", "Task"}:
        frappe.throw("Choose a project or task.")
    doc = _read_locked(doctype, name)
    if doctype == "Project":
        _company(doc.company)
    elif doc.get("project"):
        _company(_read("Project", doc.project).company)
    doc.check_permission("write")
    if str(doc.modified) != str(modified):
        frappe.throw("This record changed. Reload before saving.", frappe.TimestampMismatchError)
    try:
        doc.esafe_drive_url = safe_url(url, drive=True)
    except ValueError as exc:
        frappe.throw(str(exc))
    doc.save()
    return drive_link(doctype, name)


@frappe.whitelist()
def resource_load(start, end, company=None):
    """Company-scoped busy totals include restricted projects without revealing their details."""
    require_access()
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    if not 0 <= (b - a).days <= 92:
        frappe.throw("Choose a date range of up to 93 days.")
    resource_filters = {"company": _company(company)} if company else {}
    resources = [_read("ESAFE Resource", n) for n in frappe.get_list("ESAFE Resource", filters=resource_filters, pluck="name", limit_page_length=501)]
    if len(resources) > 500:
        frappe.throw("Too many employee calendars. Narrow your company permissions.")
    result = []
    for resource in resources:
        _require_scope(resource)
        # Intentionally return busy hours only, never hidden project/task IDs or notes.
        allocations = frappe.get_all("ESAFE Allocation", filters={"resource": resource.name, "allocation_date": ["between", [start, end]]}, fields=["allocation_date", "task", "hours", "status"], limit_page_length=10001)
        appointments = frappe.get_all("ESAFE Appointment", filters={"resource": resource.name, "start_local": ["between", [start, end + "T23:59"]]}, fields=["start_local", "task", "start_utc", "end_utc", "status"], limit_page_length=10001)
        if len(allocations) > 10000 or len(appointments) > 10000:
            frappe.throw("Too many scheduling records. Choose a shorter date range.")
        for i in range((b - a).days + 1):
            day = str(a + timedelta(days=i))
            result.append({"resource": resource.name, "day": day, "available": rules.capacity(resource.as_dict(), day), "used": rules.load_hours([x for x in allocations if str(x.allocation_date) == day], [x for x in appointments if x.start_local[:10] == day])})
    return result
