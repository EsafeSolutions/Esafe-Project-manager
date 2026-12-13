from frappe.model.document import Document


class ESAFEEvidence(Document):
    def validate(self):
        if not self.is_new():
            import frappe
            frappe.throw("Photo evidence is immutable.")
