"""Actual controller/service checks at a mocked Frappe boundary; not SQL concurrency tests."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch
from test_handover_service import Boundary, ValidationError, Denied


class OperationsService(unittest.TestCase):
    def setUp(self):
        self.b = Boundary()
        self.roles = ["Projects User"]
        self.b.frappe.get_roles = lambda user=None: self.roles
        self.b.frappe.session = types.SimpleNamespace(user="worker@example.test")
        self.b.frappe.flags = types.SimpleNamespace(get=lambda key: False)
        self.b.frappe.has_permission = lambda dt, kind, doc=None, **kw: kind in self.b.docs[dt, doc].perms
        self.b.frappe.get_list = self.get_list
        self.conflict = False
        self.b.frappe.db.sql = self.sql
        self.b.frappe.db.escape = lambda value: "'" + value.replace("'", "''") + "'"
        self.resource = self.add("ESAFE Resource", "R", company="ESAFE", display_name="Employee", enabled=1, timezone="Asia/Colombo", daily_hours=8, working_days="0,1,2,3,4", work_start="09:00", work_end="17:00", exceptions=[], user=None, employee_id=None)
        self.task = self.add("Task", "T", project="P-A", subject="Inspect")
        self.add("Task", "OTHER", project="P-B")
        self.scope = patch.dict(sys.modules, {"frappe": self.b.frappe, "esafe_project_manager.api": self.b.api})
        self.scope.start()
        path = Path(__file__).resolve().parents[1] / "esafe_project_manager" / "operations.py"
        spec = importlib.util.spec_from_file_location("esafe_operations_under_test", path)
        self.service = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.service)

    def tearDown(self):
        self.scope.stop()

    def add(self, dt, name, **fields):
        doc = self.b.add(dt, name, **fields)
        doc.get_doc_before_save = lambda: None
        doc.is_new = lambda: True
        return doc

    def get_list(self, dt, filters=None, **kwargs):
        if dt == "Company":
            name = (filters or {}).get("name")
            return [name] if name in self.b.allowed_companies else [] if name else list(self.b.allowed_companies)
        return [name for (doctype, name), doc in self.b.docs.items() if doctype == dt and "read" in doc.perms]

    def sql(self, query, args):
        if "ESAFE Appointment" in query and "start_utc<" in query:
            return [("busy",)] if self.conflict else []
        return []

    def appointment(self, **changes):
        fields = dict(company="ESAFE", project="P-A", task="T", resource="R", title="Review", status="Scheduled", start_local="2026-12-14T09:00", end_local="2026-12-14T10:00")
        fields.update(changes)
        return self.add("ESAFE Appointment", "A", **fields)

    def test_controller_validates_booking_and_conflict(self):
        doc = self.appointment()
        self.service.validate_record(doc)
        self.assertEqual(str(doc.start_utc), "2026-12-14 03:30:00")
        self.conflict = True
        with self.assertRaisesRegex(ValidationError, "already has"):
            self.service.validate_record(doc)

    def test_task_parent_and_company_must_match(self):
        with self.assertRaisesRegex(ValidationError, "belong"):
            self.service.validate_record(self.appointment(task="OTHER"))
        self.resource.company = "Private"
        with self.assertRaisesRegex(ValidationError, "same company"):
            self.service.validate_record(self.appointment(task="T"))

    def test_readable_project_is_not_write_authority(self):
        self.b.docs["Project", "P-A"].perms = {"read"}
        with self.assertRaises(Denied):
            self.service.validate_record(self.appointment())

    def test_resource_edit_requires_manager_even_via_controller(self):
        with self.assertRaises(Denied):
            self.service.validate_record(self.resource)
        self.roles.append("Projects Manager")
        self.service.validate_record(self.resource)

    def test_unavailable_resource_rejects_booking(self):
        self.resource.enabled = 0
        with self.assertRaisesRegex(ValidationError, "available"):
            self.service.validate_record(self.appointment())

    def test_permission_hook_checks_project_task_and_company(self):
        doc = self.appointment()
        self.assertTrue(self.service.record_permission(doc))
        self.task.perms = set()
        self.assertFalse(self.service.record_permission(doc))
        self.task.perms = {"read", "write"}
        doc.company = "Private"
        self.assertFalse(self.service.record_permission(doc))

    def test_query_contains_accessible_project_and_task_scope(self):
        self.task.perms = set()
        condition = self.service.appointment_query()
        self.assertIn("`tabESAFE Appointment`.company", condition)
        self.assertNotIn("'T'", condition)
        self.assertIn("coalesce", condition)

    def test_drive_validation_rejects_spoofed_hosts_and_nonfolders(self):
        for value in ("javascript:alert(1)", "http://drive.google.com/drive/folders/id", "https://drive.google.com.evil.test/drive/folders/id", "https://drive.google.com/drive/u/0/my-drive"):
            with self.assertRaises(ValueError):
                self.service.safe_url(value, True)
        self.assertIn("folders", self.service.safe_url("https://drive.google.com/drive/u/0/folders/id", True))

    def test_board_task_tags_cannot_cross_project(self):
        board = self.add("ESAFE Board", "B", project="P-A", company="ESAFE")
        with self.assertRaisesRegex(ValueError, "Tagged"):
            self.service.validate_canvas({"cards": [{"id": "1", "type": "note", "task": "OTHER"}]}, board)

    def test_private_file_permission_revoked_with_parent(self):
        parent = self.add("ESAFE Board", "B", project="P-A", company="ESAFE")
        file = self.add("File", "F", attached_to_doctype="ESAFE Board", attached_to_name="B", is_private=1)
        self.assertTrue(self.service.protected_file_permission(file))
        self.assertFalse(self.service.protected_file_permission(file, ptype="write"))
        self.b.docs["Project", "P-A"].perms = set()
        self.assertFalse(self.service.protected_file_permission(file))

    def test_untrusted_generic_upload_is_rejected(self):
        self.add("ESAFE Board", "B", project="P-A", company="ESAFE")
        file = self.add("File", "F", attached_to_doctype="ESAFE Board", attached_to_name="B", is_private=1)
        with self.assertRaisesRegex(ValidationError, "uploader"):
            self.service.validate_file(file)
