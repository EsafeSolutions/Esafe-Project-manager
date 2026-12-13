from frappe.model.document import Document
from esafe_project_manager.operations import validate_record


class ESAFEChecklistTemplate(Document):
    def validate(self):
        validate_record(self)
