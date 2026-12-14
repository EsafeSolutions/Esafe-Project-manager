"""Disposable Frappe v16 bench tests; no Google network calls or real credentials."""
from unittest.mock import patch
import uuid

import frappe
from frappe.tests import IntegrationTestCase

from esafe_project_manager import calendar


class TestESAFECalendarConnection(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        frappe.set_user("Administrator")
        frappe.db.savepoint("esafe_calendar_test")
        self.user = "calendar-" + uuid.uuid4().hex[:8] + "@example.test"
        frappe.get_doc({"doctype": "User", "email": self.user, "first_name": "Calendar QA",
            "send_welcome_email": 0, "roles": [{"role": "Projects User"}]}).insert()
        self.task = frappe.get_doc({"doctype": "Task", "subject": "Calendar QA", "exp_end_date": "2026-12-31"}).insert()
        self.connection = frappe.get_doc({"doctype": calendar.CONNECTION, "user": self.user,
            "google_subject": "fictional-google-subject", "google_email": "fictional@example.test",
            "enabled": 1, "refresh_token": "fictional-test-token"}).insert(ignore_permissions=True)

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback(save_point="esafe_calendar_test")
        super().tearDown()

    def test_tokens_are_encrypted_and_generic_access_is_denied(self):
        self.assertNotEqual(frappe.db.get_value(calendar.CONNECTION, self.connection.name, "refresh_token"), "fictional-test-token")
        self.assertEqual(self.connection.get_password("refresh_token"), "fictional-test-token")
        frappe.set_user(self.user)
        self.assertFalse(frappe.has_permission(calendar.CONNECTION, "read", doc=self.connection))
        self.assertNotIn("refresh_token", calendar.status())

    def test_link_deduplication_and_session_scoping(self):
        # Administrator gets its own connection; another user's is never selected.
        self.assertIsNone(calendar._connection(False))
        frappe.set_user(self.user)
        with patch.object(calendar, "_enqueue"):
            calendar.link_tasks([self.task.name, self.task.name])
            calendar.link_tasks([self.task.name])
        self.assertEqual(frappe.db.count(calendar.LINK, {"connection": self.connection.name}), 1)
        self.assertEqual(calendar.task_status([self.task.name])[0]["sync_status"], "Queued")
        frappe.set_user("Administrator")
        self.assertEqual(calendar.task_status([self.task.name]), [])

    def test_disconnect_deletes_encrypted_token_and_links_without_google_calls(self):
        frappe.set_user(self.user)
        with patch.object(calendar, "_enqueue"), patch.object(calendar, "_request") as request:
            calendar.link_tasks([self.task.name])
            calendar.disconnect()
            request.assert_not_called()
        self.assertFalse(frappe.db.exists(calendar.CONNECTION, self.connection.name))
        self.assertFalse(frappe.db.exists(calendar.LINK, {"connection": self.connection.name}))
