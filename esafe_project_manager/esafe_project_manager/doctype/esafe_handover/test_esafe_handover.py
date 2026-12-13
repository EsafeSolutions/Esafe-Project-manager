"""Database tests for a disposable site with optional CRM/Helpdesk fixtures.

These tests intentionally do not create source-app customer messages or change sales stages.
Supply a won deal and an active ticket on the test site to exercise their real controllers.
"""
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from esafe_project_manager import api, integrations


class TestESAFEHandover(IntegrationTestCase):
    def setUp(self):
        super().setUp()
        frappe.set_user("Administrator")
        self.savepoint = "esafe_handover_test"
        frappe.db.savepoint(self.savepoint)
        self.company = frappe.db.get_value("Company", {}, "name")
        self.customer = frappe.db.get_value("Customer", {}, "name")

    def tearDown(self):
        frappe.set_user("Administrator")
        frappe.db.rollback(save_point=self.savepoint)
        super().tearDown()

    def won_deal(self):
        if not integrations._available("deal") or not self.company or not self.customer:
            self.skipTest("Requires CRM, Company, Customer and a won deal on a disposable test site.")
        statuses = frappe.get_all("CRM Deal Status", filters={"type": "Won"}, pluck="name")
        names = frappe.get_all("CRM Deal", filters={"status": ["in", statuses]},
                                pluck="name", limit_page_length=100) if statuses else []
        for name in names:
            if not integrations._existing("deal", name):
                return frappe.get_doc("CRM Deal", name)
        self.skipTest("Create an unlinked won CRM deal fixture on the test site.")

    def active_ticket(self):
        if not integrations._available("ticket") or not self.company or not self.customer:
            self.skipTest("Requires Helpdesk, Company, Customer and an active ticket fixture.")
        statuses = frappe.get_all("HD Ticket Status", filters={"category": ["in", ["Open", "Paused"]]}, pluck="name")
        filters = {"status": ["in", statuses], "is_merged": 0}
        names = frappe.get_all("HD Ticket", filters=filters, pluck="name", limit_page_length=100) if statuses else []
        for name in names:
            if not integrations._existing("ticket", name):
                return frappe.get_doc("HD Ticket", name)
        self.skipTest("Create an unlinked open or paused Helpdesk ticket fixture on the test site.")

    def project_input(self, source=None):
        customer = integrations._mapped_customer("deal", source) if source else None
        return {"project_name": "ESAFE handover test " + frappe.generate_hash(length=8),
                "company": self.company, "customer": customer or self.customer, "notes": "Reviewed scope"}

    def test_won_deal_conversion_is_idempotent_and_preserves_source(self):
        source = self.won_deal()
        snapshot = source.as_dict()
        first = integrations.convert_deal(source.name, str(source.modified), self.project_input(source), True)
        second = integrations.convert_deal(source.name, "stale retry", {}, True)
        self.assertEqual(first["target_name"], second["target_name"])
        self.assertTrue(second["already_linked"])
        source.reload()
        self.assertEqual(snapshot, source.as_dict())
        self.assertEqual(len(integrations.target_links("Project", first["project"])), 1)

    def test_ticket_completion_never_resolves_or_updates_source(self):
        source = self.active_ticket()
        snapshot = source.as_dict()
        data = self.project_input()
        data["customer"] = integrations._mapped_customer("ticket", source) or self.customer
        project = api.create_project(data)
        first = integrations.convert_ticket(source.name, str(source.modified), project["name"],
                                              {"subject": "Investigate issue", "status": "Completed"}, True)
        second = integrations.convert_ticket(source.name, "stale retry", project["name"], {}, True)
        self.assertEqual(first["target_name"], second["target_name"])
        task = frappe.get_doc("Task", first["target_name"])
        self.assertEqual(task.status, "Open")
        task.status = "Completed"
        task.save()
        source.reload()
        self.assertEqual(snapshot, source.as_dict())
        self.assertEqual(integrations.target_links("Task", task.name)[0]["status"], "Completed")

    def test_request_rollback_removes_project_if_link_insert_fails(self):
        source = self.won_deal()
        data = self.project_input(source)
        frappe.db.savepoint("esafe_failed_conversion")
        with patch.object(integrations, "_save_link", side_effect=RuntimeError("Injected failure")):
            with self.assertRaises(RuntimeError):
                integrations.convert_deal(source.name, str(source.modified), data, True)
        # Simulate the failed POST transaction boundary; no conversion service commits explicitly.
        frappe.db.rollback(save_point="esafe_failed_conversion")
        self.assertFalse(frappe.db.exists("Project", {"project_name": data["project_name"]}))
        self.assertIsNone(integrations._existing("deal", source.name))

    def test_stale_revision_and_direct_ledger_edit_are_rejected(self):
        source = self.won_deal()
        with self.assertRaises(frappe.TimestampMismatchError):
            integrations.convert_deal(source.name, "old revision", self.project_input(source), True)
        integrations.convert_deal(source.name, str(source.modified), self.project_input(source), True)
        ledger = integrations._existing("deal", source.name)
        ledger.source_status = "Forged"
        with self.assertRaises(frappe.ValidationError):
            ledger.save()

    def test_project_roles_do_not_grant_generic_ledger_access(self):
        email = "esafe-handover-member@example.test"
        if not frappe.db.exists("User", email):
            frappe.get_doc({"doctype": "User", "email": email, "first_name": "ESAFE Handover Test",
                            "send_welcome_email": 0, "roles": [{"role": "Projects User"}]}).insert()
        frappe.set_user(email)
        self.assertFalse(frappe.has_permission("ESAFE Handover", "create"))
        self.assertFalse(frappe.has_permission("ESAFE Handover", "read"))
        with self.assertRaises(frappe.PermissionError):
            frappe.get_list("ESAFE Handover", fields=["name"])
