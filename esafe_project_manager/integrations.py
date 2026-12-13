"""Reviewed, same-site handovers. No source status, SLA, message or comment is changed."""
import frappe
from frappe import _

from esafe_project_manager import api
from esafe_project_manager.handover_rules import (
    confirm_customer, eligibility, handover_key, require_approval, source_type,
)
from esafe_project_manager.planning import text

APP_NAMES = {"deal": "crm", "ticket": "helpdesk"}
REQUIRED_FIELDS = {"deal": ("status", "organization"), "ticket": ("subject", "status", "description")}


def _doctype(kind):
    try:
        return source_type(kind)
    except ValueError as error:
        frappe.throw(str(error))


def _available(kind):
    doctype = _doctype(kind)
    return APP_NAMES[kind] in frappe.get_installed_apps() and frappe.db.exists("DocType", doctype)


def _check_schema(kind):
    doctype = _doctype(kind)
    if not _available(kind):
        frappe.throw(_("Install {0} on this Frappe site to use this connector.").format(APP_NAMES[kind]))
    meta = frappe.get_meta(doctype)
    if not all(meta.has_field(field) for field in REQUIRED_FIELDS[kind]):
        frappe.throw(_("This source schema is not supported. Check the installed app version."))
    reference = "CRM Deal Status" if kind == "deal" else "HD Ticket Status"
    field = "type" if kind == "deal" else "category"
    if not frappe.db.exists("DocType", reference) or not frappe.get_meta(reference).has_field(field):
        frappe.throw(_("This connector requires status classification metadata. Check the app version."))


def _source(kind, name, *, lock=False, write=False):
    _check_schema(kind)
    text(name, "Source record", 140, True)
    doc = frappe.get_doc(_doctype(kind), name, for_update=lock)
    doc.check_permission("read")
    if write:
        doc.check_permission("write")
    return doc


def _safe(doc):
    # Document read permission alone does not authorize higher-permission ticket fields.
    copy = frappe.get_doc(doc.as_dict())
    copy.apply_fieldlevel_read_permissions()
    return copy


def _classification(kind, doc):
    if _safe(doc).get("status") != doc.status:
        frappe.throw(_("You need read access to the source status to review a handover."), frappe.PermissionError)
    dt, field = ("CRM Deal Status", "type") if kind == "deal" else ("HD Ticket Status", "category")
    return frappe.get_cached_value(dt, doc.status, field)


def _resolve_customer(kind, doc):
    """Only exact existing mapping fields; no fuzzy name matching or automatic customer creation."""
    candidate = None
    if kind == "deal":
        local_mapping = True
        if frappe.db.exists("DocType", "ERPNext CRM Settings"):
            settings = frappe.get_single("ERPNext CRM Settings")
            local_mapping = not bool(settings.is_erpnext_in_different_site)
            if settings.enabled and not settings.is_erpnext_in_different_site:
                candidate = doc.get("erpnext_customer")
        if local_mapping and not candidate and frappe.get_meta("Customer").has_field("crm_deal"):
            matches = frappe.get_all("Customer", filters={"crm_deal": doc.name},
                                      pluck="name", limit_page_length=2)
            if len(matches) > 1:
                frappe.throw(_("Several customers are mapped to this deal. Reconcile them in CRM first."))
            candidate = matches[0] if matches else None
    elif doc.get("customer"):
        hd_customer = api._read("HD Customer", doc.customer)
        if hd_customer.get("erpnext_customer") != _safe(hd_customer).get("erpnext_customer"):
            frappe.throw(_("The Helpdesk customer mapping is restricted."), frappe.PermissionError)
        candidate = hd_customer.get("erpnext_customer")
    if candidate:
        api._read("Customer", candidate)
    return candidate or None


def _mapped_customer(kind, doc):
    try:
        field = "erpnext_customer" if kind == "deal" else "customer"
        if doc.get(field) and _safe(doc).get(field) != doc.get(field):
            frappe.throw(_("You need read access to the source customer mapping."), frappe.PermissionError)
        return _resolve_customer(kind, doc)
    except (frappe.PermissionError, frappe.DoesNotExistError):
        frappe.clear_messages()
        frappe.throw(_("The source customer mapping is unavailable to your account. Ask an authorized user to reconcile it."),
                     frappe.PermissionError)


def _existing(kind, name):
    key = frappe.db.get_value("ESAFE Handover", {"source_doctype": _doctype(kind), "source_name": name}, "name")
    return frappe.get_doc("ESAFE Handover", key) if key else None


def _target(link):
    """Never disclose IDs, titles or status of a target the caller cannot read."""
    try:
        doc = api._read(link.target_doctype, link.target_name)
        project = doc if doc.doctype == "Project" else api._read("Project", doc.project)
        api._company(project.company)
    except (frappe.PermissionError, frappe.DoesNotExistError):
        frappe.clear_messages()
        frappe.throw(_("The linked delivery record is unavailable to your account. Ask an authorized user to check the existing handover."),
                     frappe.PermissionError)
    return {"target_type": doc.doctype, "target_name": doc.name, "project": project.name,
            "title": doc.get("project_name") if doc.doctype == "Project" else doc.subject,
            "status": doc.status}


def _link_summary(kind, name):
    link = _existing(kind, name)
    if not link:
        return None
    try:
        return {**_target(link), "restricted": False}
    except (frappe.PermissionError, frappe.DoesNotExistError):
        frappe.clear_messages()
        return {"restricted": True}


def _summary(kind, doc, *, detail=False):
    safe = _safe(doc)
    classification = _classification(kind, doc)
    reason = eligibility(kind, classification, bool(doc.get("is_merged")))
    row = {"kind": kind, "name": doc.name, "modified": str(doc.modified),
           "title": (safe.get("organization_name") or safe.get("organization") or
                     safe.get("lead_name") or doc.name) if kind == "deal" else safe.get("subject") or doc.name,
           "status": safe.get("status") or "", "status_type": classification or "Unknown",
           "eligible": reason is None, "reason": reason,
           "can_convert": bool(doc.has_permission("write")), "link": _link_summary(kind, doc.name)}
    if detail:
        row["description"] = api._plain(safe.get("next_step") if kind == "deal" else safe.get("description"))[:5000]
        row["customer_label"] = safe.get("organization_name") or safe.get("organization") if kind == "deal" else safe.get("customer")
        try:
            row["suggested_customer"] = _mapped_customer(kind, doc)
            row["mapping_error"] = None
        except (frappe.PermissionError, frappe.DoesNotExistError):
            frappe.clear_messages()
            row["suggested_customer"] = None
            row["mapping_error"] = "The source customer mapping cannot be accessed. Ask an authorized user to reconcile it."
            row["can_convert"] = False
    return row


def _capability(kind):
    installed = bool(_available(kind))
    readable = installed and bool(frappe.has_permission(_doctype(kind), "read"))
    reason = None
    if not installed:
        reason = "Not installed on this site. Remote-site connectors are not configured by this release."
    elif not readable:
        reason = "Your account cannot read this app's source records."
    else:
        try:
            _check_schema(kind)
        except frappe.ValidationError:
            frappe.clear_messages()
            reason = "The installed source schema is not supported by this connector."
    return {"installed": installed, "available": readable and reason is None, "reason": reason}


@frappe.whitelist()
def capabilities():
    api.require_access()
    return {"deal": _capability("deal"), "ticket": _capability("ticket")}


@frappe.whitelist()
def sources(kind, offset=0):
    api.require_access()
    _check_schema(kind)
    if not frappe.has_permission(_doctype(kind), "read"):
        frappe.throw(_("You cannot read these source records."), frappe.PermissionError)
    offset = max(0, min(int(offset), 100000))
    rows = frappe.get_list(_doctype(kind), fields=["name"], order_by="modified desc",
                            limit_start=offset, limit_page_length=26)
    items = []
    for row in rows[:25]:
        try:
            items.append(_summary(kind, _source(kind, row.name)))
        except frappe.PermissionError:
            frappe.clear_messages()
            continue  # App-level checks can be stricter than its list query.
    return {"items": items, "has_more": len(rows) > 25, "offset": offset}


@frappe.whitelist()
def source_detail(kind, name):
    api.require_access()
    return _summary(kind, _source(kind, name), detail=True)


def _revision(doc, modified):
    if not modified or str(doc.modified) != str(modified):
        frappe.throw(_("The source changed after you opened it. Reload and review the latest revision."),
                     frappe.TimestampMismatchError)


def _approve(approved):
    try:
        require_approval(approved)
    except ValueError as error:
        frappe.throw(str(error))


def _save_link(kind, source, target, project):
    doc = frappe.get_doc({"doctype": "ESAFE Handover", "source_key": handover_key(kind, source.name),
                          "source_doctype": source.doctype, "source_name": source.name,
                          "source_modified": source.modified, "source_status": source.status,
                          "target_doctype": target.doctype, "target_name": target.name,
                          "project": project.name, "company": project.company})
    doc.flags.esafe_handover = True
    # Deliberate narrow bypass for this internal, immutable ledger only. Both source write and
    # target create/write/company permissions have already been checked. Never bypass target saves.
    doc.insert(ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def convert_deal(name, modified, data, approved=False):
    api.require_access()
    source = _source("deal", name, lock=True, write=True)
    existing = _existing("deal", name)
    if existing:
        return {**_target(existing), "already_linked": True}
    _approve(approved)
    _revision(source, modified)
    reason = eligibility("deal", _classification("deal", source))
    if reason:
        frappe.throw(_(reason))
    data = api._payload(data)
    mapped = _mapped_customer("deal", source)
    try:
        confirm_customer(mapped, data.get("customer"), customer_required=True)
    except ValueError as error:
        frappe.throw(str(error))
    created = api.create_project(data)  # Normal Project create and company/customer checks.
    project = api._read("Project", created["name"])
    _save_link("deal", source, project, project)
    return {**_target(_existing("deal", name)), "already_linked": False}


@frappe.whitelist(methods=["POST"])
def convert_ticket(name, modified, project, data, approved=False):
    api.require_access()
    source = _source("ticket", name, lock=True, write=True)
    existing = _existing("ticket", name)
    if existing:
        return {**_target(existing), "already_linked": True}
    _approve(approved)
    _revision(source, modified)
    reason = eligibility("ticket", _classification("ticket", source), bool(source.get("is_merged")))
    if reason:
        frappe.throw(_(reason))
    parent = api._read("Project", project)
    parent.check_permission("write")
    api._company(parent.company)
    if parent.status != "Open":
        frappe.throw(_("Choose an open delivery project for this support task."))
    mapped = _mapped_customer("ticket", source)
    try:
        confirm_customer(mapped, parent.customer, customer_required=bool(source.get("customer")))
    except ValueError as error:
        frappe.throw(str(error))
    data = dict(api._payload(data))
    # Support escalation always starts as work to do. It cannot close a ticket or forge completion.
    data["status"] = "Open"
    created = api.create_task(project, data)
    task = api._read("Task", created["name"])
    _save_link("ticket", source, task, parent)
    return {**_target(_existing("ticket", name)), "already_linked": False}


@frappe.whitelist()
def target_links(target_type, name):
    api.require_access()
    if target_type not in ("Project", "Task"):
        frappe.throw(_("Unsupported target type."))
    target = api._read(target_type, name)
    company_project = target if target_type == "Project" else api._read("Project", target.project)
    api._company(company_project.company)
    filters = {"project": name} if target_type == "Project" else {"target_doctype": "Task", "target_name": name}
    rows = frappe.get_all("ESAFE Handover", filters=filters, fields=["name"], limit_page_length=100)
    result = []
    for row in rows:
        link = frappe.get_doc("ESAFE Handover", row.name)
        kind = "deal" if link.source_doctype == "CRM Deal" else "ticket"
        if not _available(kind):
            continue
        try:
            source = _source(kind, link.source_name)
            destination = _target(link)
        except (frappe.PermissionError, frappe.DoesNotExistError):
            frappe.clear_messages()
            continue
        result.append({"kind": kind, "source_name": source.name,
                       "source_status": _safe(source).get("status"), **destination})
    return result
