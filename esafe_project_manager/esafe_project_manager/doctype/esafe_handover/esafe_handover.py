import frappe
from frappe.model.document import Document

from esafe_project_manager.handover_rules import handover_key


class ESAFEHandover(Document):
    def validate(self):
        # No role receives generic create/write/delete permission on this internal ledger.
        if not self.is_new() or not self.flags.esafe_handover:
            frappe.throw("Handover records are created only by the ESAFE conversion service.")
        kind = {"CRM Deal": "deal", "HD Ticket": "ticket"}.get(self.source_doctype)
        if not kind or self.source_key != handover_key(kind, self.source_name):
            frappe.throw("Invalid handover source identity.")
        target = "Project" if kind == "deal" else "Task"
        if self.target_doctype != target:
            frappe.throw("Invalid handover target type.")
