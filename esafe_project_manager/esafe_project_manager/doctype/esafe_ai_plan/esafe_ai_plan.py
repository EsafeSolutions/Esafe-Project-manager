import frappe
from frappe.model.document import Document
from esafe_project_manager.planning import validate_plan


class ESAFEAIPlan(Document):
    def validate(self):
        validate_plan(frappe.parse_json(self.plan_json))
        if self.is_new() and (self.status != "Draft" or self.project):
            frappe.throw("New plans must be drafts without a project.")
        if not self.is_new() and not self.flags.esafe_apply:
            old = self.get_doc_before_save()
            if old and (old.status == "Applied" or self.status != old.status or self.project != old.project):
                frappe.throw("Apply plans through the ESAFE planner. Applied plans are immutable.")
