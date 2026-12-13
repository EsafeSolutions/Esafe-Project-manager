import frappe
from frappe.model.document import Document


class ESAFESettings(Document):
    def validate(self):
        if self.enable_ai and not (self.ai_model and self.get_password("api_key")):
            frappe.throw("Set a model ID and API key before enabling AI.")
