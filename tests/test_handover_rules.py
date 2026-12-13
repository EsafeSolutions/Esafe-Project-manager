import unittest

from esafe_project_manager.handover_rules import (
    confirm_customer, eligibility, handover_key, require_approval, source_type,
)


class HandoverRulesTests(unittest.TestCase):
    def test_custom_won_labels_use_classification(self):
        self.assertIsNone(eligibility("deal", "Won"))
        for status_type in ("Open", "Ongoing", "On Hold", "Lost", None):
            self.assertIn("classified as Won", eligibility("deal", status_type))

    def test_resolved_and_merged_tickets_require_helpdesk_action(self):
        self.assertIsNone(eligibility("ticket", "Open"))
        self.assertIsNone(eligibility("ticket", "Paused"))
        self.assertIn("Reopen", eligibility("ticket", "Resolved"))
        self.assertIn("Merged", eligibility("ticket", "Open", True))

    def test_source_namespace_and_full_id_prevent_mapping_collisions(self):
        self.assertNotEqual(handover_key("deal", "123"), handover_key("ticket", "123"))
        self.assertNotEqual(handover_key("ticket", "123"), handover_key("ticket", "0123"))
        self.assertEqual(handover_key("deal", "DEAL-1"), handover_key("deal", "DEAL-1"))
        self.assertEqual(len(handover_key("deal", "DEAL-1")), 64)

    def test_existing_customer_mapping_cannot_be_overridden(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            confirm_customer("Customer A", "Customer B")
        confirm_customer("Customer A", "Customer A", customer_required=True)

    def test_customer_source_cannot_be_assigned_to_an_internal_project(self):
        with self.assertRaisesRegex(ValueError, "existing ERPNext customer"):
            confirm_customer(None, None, customer_required=True)
        confirm_customer(None, None)  # Internal request with explicit approval.

    def test_only_explicit_approval_can_create_work(self):
        for value in (False, None, "true", "1", 0, "yes"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                require_approval(value)
        require_approval(True)

    def test_arbitrary_source_doctypes_and_empty_names_are_rejected(self):
        with self.assertRaises(ValueError):
            source_type("Sales Invoice")
        with self.assertRaises(ValueError):
            handover_key("deal", " ")
