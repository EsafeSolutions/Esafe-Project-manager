"""Run on a disposable ERPNext site: bench --site SITE run-tests --app esafe_project_manager."""
import json
import uuid
import frappe
from frappe.tests import IntegrationTestCase
from esafe_project_manager import api, operations


class TestESAFEResource(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        frappe.set_user("Administrator")
        frappe.db.savepoint("esafe_ops_test")
        self.company = frappe.db.get_value("Company", {}, "name")
        if not self.company:
            self.skipTest("Requires an ERPNext Company on a disposable test site.")
        self.project = api.create_project({"project_name": "Operations QA " + uuid.uuid4().hex[:8], "company": self.company})
        self.task = api.create_task(self.project["name"], {"subject": "Inspection"})
        self.resource = operations.save_record("resource", {"display_name": "QA employee", "company": self.company, "enabled": 1, "timezone": "Asia/Colombo", "daily_hours": 8, "working_days": "0,1,2,3,4", "work_start": "09:00", "work_end": "17:00"})

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback(save_point="esafe_ops_test")
        super().tearDown()

    def appointment(self, **changes):
        return {"project": self.project["name"], "task": self.task["name"], "resource": self.resource["name"], "title": "Review", "status": "Scheduled", "start_local": "2026-12-14T09:00", "end_local": "2026-12-14T10:00", **changes}

    def test_existing_native_assignment_appears_without_esafe_owner(self):
        from frappe.desk.form import assign_to
        assign_to.add({"assign_to": ["Administrator"], "doctype": "Task", "name": self.task["name"],
                       "description": "Native assignment regression", "notify": 0})
        self.assertFalse(frappe.db.get_value("Task", self.task["name"], "esafe_owner"))
        self.assertIn(self.task["name"], [r["name"] for r in api.my_tasks()])
        self.assertIn(self.task["name"], [r["name"] for r in api.list_tasks(scope="all", project=self.project["name"])["tasks"]])

    def test_native_controller_blocks_overlap_and_cancel_releases_time(self):
        first = operations.save_record("appointment", self.appointment())
        doc = frappe.get_doc({"doctype": "ESAFE Appointment", "company": self.company, **self.appointment()})
        with self.assertRaises(frappe.ValidationError):
            doc.insert()
        operations.save_record("appointment", {"status": "Cancelled"}, first["name"], str(first["modified"]))
        replacement = operations.save_record("appointment", self.appointment())
        self.assertNotEqual(first["name"], replacement["name"])

    def test_stale_revision_cannot_overwrite(self):
        first = operations.save_record("appointment", self.appointment())
        with self.assertRaises(frappe.TimestampMismatchError):
            operations.save_record("appointment", {"title": "Overwrite"}, first["name"], "old")

    def test_checklist_photo_and_required_rules_apply_in_desk(self):
        checklist = operations.save_record("checklist", {"project": self.project["name"], "task": self.task["name"], "title": "Inspection", "status": "In progress", "items": [{"item_key": "one", "label": "Inspect", "required": 1, "photo_required": 1, "result": "Pass"}]})
        doc = frappe.get_doc("ESAFE Checklist", checklist["name"])
        doc.status = "Completed"
        with self.assertRaises(frappe.ValidationError):
            doc.save()
        doc.reload(); doc.status = "Completed"; doc.items[0].result = "N/A"; doc.save()
        self.assertEqual(frappe.db.get_value("Task", self.task["name"], "status"), "Open")

    def test_board_task_tags_and_drive_links(self):
        card = {"id": "one", "type": "note", "title": "Idea", "text": "Scope", "x": 0, "y": 0, "task": self.task["name"]}
        board = operations.save_record("board", {"project": self.project["name"], "title": "Plan", "canvas": {"cards": [card]}})
        self.assertEqual(operations.get_record("board", board["name"])["canvas"]["cards"][0]["task"], self.task["name"])
        link = operations.drive_link("Task", self.task["name"])
        operations.set_drive_link("Task", self.task["name"], "https://drive.google.com/drive/folders/example", str(link["modified"]))
        self.assertIn("folders", operations.drive_link("Task", self.task["name"])["url"])
