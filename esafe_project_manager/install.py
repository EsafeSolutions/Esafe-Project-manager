import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def setup():
    """Idempotent additions only; never overwrite another app's fixtures or core DocTypes."""
    create_custom_fields({
        "Project": [
            {"fieldname": "esafe_drive_url", "label": "Google Drive Folder", "fieldtype": "Small Text",
             "insert_after": "project_name"},
            {"fieldname": "esafe_health", "label": "ESAFE Health", "fieldtype": "Select",
             "options": "Planning\nOn track\nAt risk\nOff track", "default": "Planning",
             "insert_after": "status"},
        ],
        "Task": [
            {"fieldname": "esafe_drive_url", "label": "Google Drive Folder", "fieldtype": "Small Text",
             "insert_after": "subject"},
            {"fieldname": "esafe_section", "label": "ESAFE Section", "fieldtype": "Data",
             "insert_after": "subject"},
            {"fieldname": "esafe_owner", "label": "ESAFE Accountable Owner",
             "fieldtype": "Link", "options": "User", "insert_after": "esafe_section"},
        ],
    }, update=False)
    if frappe.db.exists("DocType", "ESAFE Handover"):
        # Dynamic Links follow native source renames. Identity is the current source pair,
        # rather than a hash-derived ledger name that could collide when names are reused.
        frappe.db.add_unique("ESAFE Handover", ["source_doctype", "source_name"],
                             constraint_name="esafe_handover_source")
    frappe.clear_cache()
    if frappe.db.exists("DocType", "ESAFE Resource"):
        # Empty identities are NULL, permitting resources without a login or HRMS.
        frappe.db.add_unique("ESAFE Resource", ["user"], constraint_name="esafe_resource_user")
        frappe.db.add_unique("ESAFE Resource", ["employee_id"], constraint_name="esafe_resource_employee")
    if frappe.db.exists("DocType", "ESAFE Calendar Task"):
        frappe.db.add_unique("ESAFE Calendar Task", ["connection", "task"],
                             constraint_name="esafe_calendar_task_unique")
