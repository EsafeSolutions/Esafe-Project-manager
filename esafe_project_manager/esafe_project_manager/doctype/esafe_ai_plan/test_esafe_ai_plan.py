"""Requires an installed ERPNext test site; never point test commands at production."""
import frappe
from frappe.tests import IntegrationTestCase

from esafe_project_manager import api


class TestESAFEAIPlan(IntegrationTestCase):
    def setUp(self):
        frappe.set_user("Administrator")
        self.company = frappe.db.get_value("Company", {}, "name")
        if not self.company:
            self.skipTest("Create a Company on the ERPNext test site first.")

    def tearDown(self):
        frappe.set_user("Administrator")

    def draft(self):
        return api.preview_plan(
            "ESAFE integration test delivery", "2026-12-10", self.company, engine="Template"
        )

    def test_apply_retry_returns_the_same_project_and_native_dependencies(self):
        draft = self.draft()
        first = api.apply_plan(draft["name"], draft["plan"])
        second = api.apply_plan(draft["name"], draft["plan"])
        self.assertEqual(first["project"], second["project"])
        self.assertTrue(second["already_applied"])
        tasks = frappe.get_all("Task", filters={"project": first["project"]}, pluck="name")
        self.assertEqual(len(tasks), 6)
        dependency_count = sum(len(frappe.get_doc("Task", name).depends_on) for name in tasks)
        self.assertEqual(dependency_count, 5)

    def test_invalid_edited_plan_leaves_draft_unapplied(self):
        draft = self.draft()
        draft["plan"]["tasks"][0]["depends_on"] = ["t6"]
        with self.assertRaises(frappe.ValidationError):
            api.apply_plan(draft["name"], draft["plan"])
        self.assertEqual(frappe.db.get_value("ESAFE AI Plan", draft["name"], "status"), "Draft")
        self.assertFalse(frappe.db.get_value("ESAFE AI Plan", draft["name"], "project"))

    def test_direct_save_cannot_mark_draft_as_applied(self):
        draft = self.draft()
        doc = frappe.get_doc("ESAFE AI Plan", draft["name"])
        doc.status = "Applied"
        with self.assertRaises(frappe.ValidationError):
            doc.save()

    def test_guest_cannot_read_projects_or_apply_a_plan(self):
        draft = self.draft()
        frappe.set_user("Guest")
        with self.assertRaises(frappe.PermissionError):
            api.list_projects()
        with self.assertRaises(frappe.PermissionError):
            api.apply_plan(draft["name"], draft["plan"])

    def test_another_user_cannot_read_someone_elses_draft(self):
        draft = self.draft()
        email = "esafe-test-member@example.test"
        if not frappe.db.exists("User", email):
            frappe.get_doc({"doctype": "User", "email": email, "first_name": "ESAFE Test",
                            "send_welcome_email": 0, "roles": [{"role": "Projects User"}]}).insert()
        frappe.set_user(email)
        with self.assertRaises(frappe.PermissionError):
            api.apply_plan(draft["name"], draft["plan"])
