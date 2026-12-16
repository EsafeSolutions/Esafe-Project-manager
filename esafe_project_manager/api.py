"""Permission-checked first-slice API. All mutations use normal document validation."""
import html
import json

import frappe
from frappe import _
from frappe.utils import cint, getdate, strip_html

from esafe_project_manager.planning import PRIORITIES, STATUSES, text, validate_plan

PROJECT_FIELDS = ["name", "project_name", "status", "company", "customer", "notes",
                  "expected_start_date", "expected_end_date", "esafe_health", "modified", "percent_complete"]
TASK_FIELDS = ["name", "subject", "project", "status", "priority", "description",
               "exp_start_date", "exp_end_date", "expected_time", "esafe_section",
               "esafe_owner", "modified"]


def can_access():
    return frappe.session.user != "Guest" and bool(
        set(frappe.get_roles()) & {"Projects User", "Projects Manager", "System Manager"}
    )


def require_access():
    if not can_access():
        frappe.throw(_("A Projects role is required."), frappe.PermissionError)


def _payload(value):
    value = frappe.parse_json(value) if isinstance(value, str) else value
    if not isinstance(value, dict):
        frappe.throw(_("Expected an object."))
    return value


def _read(doctype, name):
    doc = frappe.get_doc(doctype, name)
    doc.check_permission("read")
    return doc


def _create_permission(doctype):
    if not frappe.has_permission(doctype, "create"):
        frappe.throw(_("You cannot create {0} records.").format(doctype), frappe.PermissionError)


def _plain(value):
    return html.unescape(strip_html(value or ""))


def _project(doc):
    row = {field: doc.get(field) for field in PROJECT_FIELDS}
    row["notes"] = _plain(row["notes"])
    return row


def _task(doc):
    row = {field: doc.get(field) for field in TASK_FIELDS}
    row["description"] = _plain(row["description"])
    row["project"] = row["project"] or ""
    return row


def _company(name):
    text(name, "Company", 140, True)
    _read("Company", name)
    # Explicit company restriction check, including sites without company permission inheritance.
    allowed = frappe.get_list("Company", filters={"name": name}, pluck="name", limit_page_length=1)
    if not allowed:
        frappe.throw(_("Company is not available to you."), frappe.PermissionError)
    return name


@frappe.whitelist()
def bootstrap():
    require_access()
    settings = frappe.get_single("ESAFE Settings")
    companies = frappe.get_list("Company", fields=["name"], limit_page_length=100)
    users = [{"name": frappe.session.user, "full_name": frappe.db.get_value("User", frappe.session.user, "full_name")}]
    if frappe.has_permission("User", "read"):
        users = frappe.get_list("User", filters={"enabled": 1, "user_type": "System User"},
                                fields=["name", "full_name"], limit_page_length=100)
    customers = []
    if frappe.has_permission("Customer", "read"):
        customers = frappe.get_list("Customer", fields=["name", "customer_name"], limit_page_length=100)
    return {"user": frappe.session.user, "companies": companies, "users": users,
            "customers": customers, "ai_enabled": bool(settings.enable_ai),
            "can_create_project": frappe.has_permission("Project", "create"),
            "can_create_task": frappe.has_permission("Task", "create"),
            "can_manage_settings": "System Manager" in frappe.get_roles(),
            "can_manage_resources": bool(set(frappe.get_roles()) & {"Projects Manager", "System Manager"})}


@frappe.whitelist()
def list_projects(company=None):
    require_access()
    filters = {"company": _company(company)} if company else {}
    rows = frappe.get_list("Project", filters=filters, fields=PROJECT_FIELDS, order_by="modified desc", limit_page_length=100)
    # Intentionally no global task counts: project and task permissions can differ.
    return [_project(row) for row in rows]


@frappe.whitelist()
def project_detail(name):
    require_access()
    project = _read("Project", name)
    tasks = frappe.get_list("Task", filters={"project": name}, fields=TASK_FIELDS,
                            order_by="creation asc", limit_page_length=500)
    return {"project": _project(project), "tasks": [_task(row) for row in tasks],
            "can_write": project.has_permission("write")}


def _assigned_task_names(include_completed=False):
    """Native ToDo assignments supplement ESAFE ownership; both reads retain permissions."""
    if not frappe.has_permission("ToDo", "read"):
        return [], False
    try:
        rows = frappe.get_list("ToDo", filters={"reference_type": "Task",
            "allocated_to": frappe.session.user,
            "status": ["in", ["Open", "Closed"] if include_completed else ["Open"]]},
            fields=["reference_name", "status"], limit_page_length=0)
    except frappe.PermissionError:
        frappe.clear_messages()
        return [], False
    assigned = {r.get("reference_name") for r in rows if r.get("status") == "Open" and r.get("reference_name")}
    closed = {r.get("reference_name") for r in rows if r.get("status") == "Closed" and r.get("reference_name")}
    if closed:
        # A manually closed/unassigned ToDo must not keep an active task in My Tasks.
        assigned.update(frappe.get_list("Task", filters={"name": ["in", sorted(closed)],
            "status": ["in", ["Completed", "Cancelled"]]}, pluck="name", limit_page_length=0))
    return sorted(assigned), True


@frappe.whitelist()
def list_tasks(scope="mine", project=None, search=None, include_completed=0, start=0, page_length=100, company=None):
    require_access()
    if scope not in {"mine", "all"}:
        frappe.throw(_("Choose My Tasks or All accessible tasks."))
    try:
        start, page_length = int(start), int(page_length)
        if start < 0 or not 1 <= page_length <= 500:
            raise ValueError
    except (ValueError, TypeError):
        frappe.throw(_("Choose a valid task page and page size (1–500)."))
    filters, or_filters = {}, []
    if company:
        filters["company"] = _company(company)
    if project:
        _read("Project", project)
        filters["project"] = project
    try:
        search = text(search or "", "Task search", 200)
    except ValueError as exc:
        frappe.throw(str(exc))
    if search:
        filters["subject"] = ["like", "%" + search + "%"]
    if not cint(include_completed):
        filters["status"] = ["not in", ["Completed", "Cancelled"]]
    native_assignments = True
    if scope == "mine":
        assigned, native_assignments = _assigned_task_names(bool(cint(include_completed)))
        or_filters = [["esafe_owner", "=", frappe.session.user]]
        if assigned:
            or_filters.append(["name", "in", assigned])
    # No get_all/ignore_permissions: assignment is a filter, never a permission grant.
    tasks = frappe.get_list("Task", filters=filters, or_filters=or_filters, fields=TASK_FIELDS,
        order_by="exp_end_date asc, modified desc, name asc", limit_start=start,
        limit_page_length=page_length + 1)
    return {"tasks": [_task(row) for row in tasks[:page_length]], "has_more": len(tasks) > page_length,
            "start": start, "page_length": page_length, "native_assignments_available": native_assignments}


@frappe.whitelist()
def my_tasks(company=None):
    # Keep the dashboard's array contract while including existing native assignments.
    return list_tasks(include_completed=1, page_length=500, company=company)["tasks"]


@frappe.whitelist(methods=["POST"])
def create_project(data):
    require_access()
    _create_permission("Project")
    data = _payload(data)
    company = _company(data.get("company"))
    customer = data.get("customer") or None
    if customer:
        _read("Customer", customer)
    start, end = data.get("expected_start_date") or None, data.get("expected_end_date") or None
    if start and end and getdate(end) < getdate(start):
        frappe.throw(_("The project due date must follow its start date."))
    doc = frappe.get_doc({"doctype": "Project", "project_name": text(data.get("project_name"), "Project name", 140, True),
                          "company": company, "customer": customer, "status": "Open", "esafe_health": "Planning",
                          "expected_start_date": start, "expected_end_date": end,
                          "notes": html.escape(text(data.get("notes", ""), "Description")),
                          "percent_complete_method": "Task Completion"}).insert()
    return _project(doc)


@frappe.whitelist(methods=["POST"])
def update_project(name, data, modified):
    require_access()
    doc = _read("Project", name)
    doc.check_permission("write")
    if str(doc.modified) != modified:
        frappe.throw(_("This project changed. Reload before saving."), frappe.TimestampMismatchError)
    data = _payload(data)
    if data.get("status") not in ("Open", "On hold", "Completed", "Cancelled"):
        frappe.throw(_("Unsupported project status."))
    if data.get("esafe_health") not in ("Planning", "On track", "At risk", "Off track"):
        frappe.throw(_("Unsupported project health."))
    doc.status, doc.esafe_health = data["status"], data["esafe_health"]
    doc.save()
    return _project(doc)


def _task_values(data):
    status = data.get("status", "Open")
    priority = data.get("priority", "Medium")
    if status not in STATUSES or priority not in PRIORITIES:
        frappe.throw(_("Unsupported task status or priority."))
    owner = data.get("esafe_owner") or None
    if owner:
        # Assignment is an explicit action; restrict targets to enabled system users.
        user = _read("User", owner) if owner != frappe.session.user else frappe.get_doc("User", owner)
        if not user.enabled or user.user_type != "System User":
            frappe.throw(_("Choose an enabled system user."))
    start, end = data.get("exp_start_date") or None, data.get("exp_end_date") or None
    if start and end and getdate(end) < getdate(start):
        frappe.throw(_("Task due date must follow its start date."))
    hours = data.get("expected_time", 0)
    if isinstance(hours, bool) or not isinstance(hours, (int, float)) or not 0 <= hours <= 10000:
        frappe.throw(_("Effort must be between 0 and 10000 hours."))
    return {"subject": text(data.get("subject"), "Task title", 140, True), "status": status,
            "priority": priority, "description": html.escape(text(data.get("description", ""), "Description")),
            "exp_start_date": start, "exp_end_date": end, "expected_time": hours,
            "esafe_section": text(data.get("esafe_section") or "Delivery", "Section", 100, True),
            "esafe_owner": owner}


def _sync_owner(doc, previous=None):
    from frappe.desk.form import assign_to
    if previous and previous != doc.esafe_owner:
        assign_to.remove("Task", doc.name, previous)
    if doc.esafe_owner and doc.status not in ("Completed", "Cancelled") and not frappe.db.exists(
        "ToDo", {"reference_type": "Task", "reference_name": doc.name,
                 "allocated_to": doc.esafe_owner, "status": "Open"}
    ):
        assign_to.add({"assign_to": [doc.esafe_owner], "doctype": "Task", "name": doc.name,
                       "description": doc.subject, "notify": 0})


@frappe.whitelist(methods=["POST"])
def create_task(project, data):
    require_access()
    _create_permission("Task")
    parent = _read("Project", project)
    parent.check_permission("write")
    doc = frappe.get_doc({"doctype": "Task", "project": project, "company": parent.company,
                          **_task_values(_payload(data))}).insert()
    _sync_owner(doc)
    return _task(doc)


@frappe.whitelist(methods=["POST"])
def update_task(name, data, modified):
    require_access()
    doc = _read("Task", name)
    doc.check_permission("write")
    if doc.project:
        _read("Project", doc.project)
    if str(doc.modified) != modified:
        frappe.throw(_("This task changed. Reload before saving."), frappe.TimestampMismatchError)
    previous = doc.esafe_owner
    data = _payload(data)
    values = _task_values(data)
    # A status/owner edit must not erase existing ERPNext rich text or scheduling times.
    if data.get("description", "") == _plain(doc.description):
        values.pop("description", None)
    for field in ("exp_start_date", "exp_end_date"):
        if data.get(field) and doc.get(field) and data[field] == str(doc.get(field))[:10]:
            values.pop(field, None)
    doc.update(values)
    doc.save()
    _sync_owner(doc, previous)
    return _task(doc)


@frappe.whitelist(methods=["POST"])
def preview_plan(brief, start_date, company, engine="Template", template_id=""):
    require_access()
    _create_permission("Project")
    _create_permission("ESAFE AI Plan")
    _company(company)
    from esafe_project_manager.ai import generate_plan
    try:
        plan = generate_plan(brief, start_date, engine, template_id)
    except ValueError as error:
        frappe.throw(str(error))
    doc = frappe.get_doc({"doctype": "ESAFE AI Plan", "title": plan["title"], "company": company,
                          "engine": engine, "status": "Draft", "brief": brief,
                          "plan_json": json.dumps(plan)}).insert()
    return {"name": doc.name, "plan": plan, "engine": engine}


@frappe.whitelist(methods=["POST"])
def apply_plan(name, plan):
    require_access()
    # A row lock makes concurrent clicks/retries return the same created project.
    doc = frappe.get_doc("ESAFE AI Plan", name, for_update=True)
    doc.check_permission("read")
    doc.check_permission("write")
    if doc.status == "Applied":
        return {"project": _read("Project", doc.project).name, "already_applied": True}
    _create_permission("Project")
    _create_permission("Task")
    _company(doc.company)
    try:
        plan = validate_plan(_payload(plan))
    except (ValueError, TypeError) as error:
        frappe.throw(str(error))
    project = frappe.get_doc({"doctype": "Project", "project_name": plan["title"], "company": doc.company,
                              "notes": html.escape(plan["summary"]), "status": "Open", "esafe_health": "Planning",
                              "expected_start_date": plan["start_date"],
                              "expected_end_date": max(row["due_date"] for row in plan["tasks"]),
                              "percent_complete_method": "Task Completion"}).insert()
    created = {}
    for row in plan["tasks"]:
        task = frappe.get_doc({"doctype": "Task", "project": project.name, "company": doc.company,
                               "subject": row["title"], "status": "Open", "priority": "Medium",
                               "esafe_section": row["section"], "expected_time": row["hours"],
                               "exp_start_date": row["start_date"], "exp_end_date": row["due_date"]}).insert()
        created[row["id"]] = task
    for row in plan["tasks"]:
        if row["depends_on"]:
            task = created[row["id"]]
            for dep in row["depends_on"]:
                task.append("depends_on", {"task": created[dep].name})
            task.save()
    doc.flags.esafe_apply = True
    doc.status, doc.project, doc.plan_json = "Applied", project.name, json.dumps(plan)
    doc.save()
    # Frappe commits the entire successful POST; any error rolls back every new record.
    return {"project": project.name, "already_applied": False}
