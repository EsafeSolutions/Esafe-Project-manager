"""Exercise the real service with an in-memory Frappe boundary, not a database substitute.

These tests cover authorization/order and side effects. Real database locking/rollback still
requires the separately supplied ERPNext bench tests.
"""
import copy
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

import esafe_project_manager


class ValidationError(Exception):
    pass


class Denied(Exception):
    pass


class Missing(Exception):
    pass


class Stale(ValidationError):
    pass


class Doc:
    def __init__(self, store, doctype, name, **fields):
        self.store, self.doctype, self.name = store, doctype, name
        self.perms = {"read", "write"}
        self.flags = types.SimpleNamespace()
        self.modified = "2026-12-10 08:30:00.000000"
        self.__dict__.update(fields)

    def get(self, key, default=None):
        return getattr(self, key, default)

    def check_permission(self, permission):
        if permission not in self.perms:
            raise Denied(f"Restricted {self.doctype} {self.name}")

    def has_permission(self, permission):
        return permission in self.perms

    def as_dict(self):
        return {k: copy.deepcopy(v) for k, v in self.__dict__.items()
                if k not in ("store", "perms", "flags")}

    def apply_fieldlevel_read_permissions(self):
        for field in self.store.hidden.get(self.doctype, []):
            self.__dict__.pop(field, None)

    def insert(self, ignore_permissions=False):
        assert self.doctype == "ESAFE Handover"
        assert ignore_permissions and self.flags.esafe_handover
        if (self.doctype, self.name) in self.store.docs:
            raise ValidationError("Duplicate source key")
        self.store.docs[self.doctype, self.name] = self
        return self


class Boundary:
    def __init__(self):
        self.docs, self.hidden, self.locks = {}, {}, []
        self.apps = ["erpnext", "crm", "helpdesk"]
        self.allowed_companies = {"ESAFE"}
        self.allow_access = True
        self.allow_create_project = True
        self.allow_create_task = True
        self.creates = []
        self.crm_remote = False
        self.customer_link_field = False
        self.add("CRM Deal", "DEAL-1", status="Contract signed", organization="Apex",
                 organization_name="Apex", erpnext_customer="Customer A", next_step="Confirm delivery")
        self.add("CRM Deal Status", "Contract signed", type="Won")
        self.add("CRM Deal Status", "Lost", type="Lost")
        self.add("HD Ticket Status", "Open", category="Open")
        self.add("HD Ticket Status", "Closed", category="Resolved")
        self.add("HD Ticket", "1042", subject="Repair recording gaps", status="Open",
                 description="Investigate the public issue", customer="HD A", is_merged=0)
        self.add("HD Customer", "HD A", erpnext_customer="Customer A")
        self.add("Customer", "Customer A")
        self.add("Customer", "Customer B")
        self.add("Project", "P-A", company="ESAFE", customer="Customer A", status="Open", project_name="Apex delivery")
        self.add("Project", "P-B", company="ESAFE", customer="Customer B", status="Open", project_name="Other delivery")
        self.add("Project", "P-PRIVATE", company="Private", customer="Customer A", status="Open", project_name="Private project")
        self.api = types.SimpleNamespace(require_access=self.access, _payload=lambda value: value,
                                         _read=self.read, _company=self.company,
                                         _plain=lambda value: value or "", create_project=self.project,
                                         create_task=self.task)
        self.frappe = types.ModuleType("frappe")
        for name, value in {
            "_": lambda value: value, "whitelist": lambda **kwargs: lambda fn: fn,
            "PermissionError": Denied, "ValidationError": ValidationError,
            "DoesNotExistError": Missing, "TimestampMismatchError": Stale,
            "get_installed_apps": lambda: self.apps, "get_doc": self.get_doc,
            "get_meta": lambda dt: types.SimpleNamespace(has_field=lambda field: field != "crm_deal" or self.customer_link_field),
            "get_single": lambda dt: types.SimpleNamespace(enabled=True, is_erpnext_in_different_site=self.crm_remote),
            "get_cached_value": lambda dt, name, field: self.docs[dt, name].get(field),
            "clear_messages": lambda: None, "throw": self.throw,
            "get_all": self.get_all, "get_list": self.get_all,
            "has_permission": lambda dt, permission: True,
            "db": types.SimpleNamespace(exists=self.exists, get_value=self.get_value),
        }.items():
            setattr(self.frappe, name, value)

    def add(self, dt, name, **fields):
        doc = Doc(self, dt, name, **fields)
        self.docs[dt, name] = doc
        return doc

    def exists(self, dt, name):
        if dt == "DocType":
            return name  # The test schema includes each required field.
        return name if (dt, name) in self.docs else None

    def get_doc(self, dt, name=None, **options):
        if isinstance(dt, dict):
            fields = dict(dt)
            doctype = fields.pop("doctype")
            key = fields.pop("name", None) or f"HANDOVER-{len(self.docs)}"
            return Doc(self, doctype, key, **fields)
        if options.get("for_update"):
            self.locks.append((dt, name))
        if (dt, name) not in self.docs:
            raise Missing(name)
        return self.docs[dt, name]

    def get_value(self, dt, filters, field):
        for (doctype, _), doc in self.docs.items():
            if doctype == dt and all(doc.get(k) == value for k, value in filters.items()):
                return doc.get(field)
        return None

    def get_all(self, dt, filters=None, fields=None, pluck=None, **options):
        result = [doc for (doctype, _), doc in self.docs.items() if doctype == dt
                  and all(doc.get(k) == value for k, value in (filters or {}).items())]
        return [doc.get(pluck) for doc in result] if pluck else [types.SimpleNamespace(name=doc.name) for doc in result]

    @staticmethod
    def throw(message, exception=ValidationError):
        raise exception(message)

    def access(self):
        if not self.allow_access:
            raise Denied("ESAFE access denied")

    def read(self, dt, name):
        doc = self.get_doc(dt, name)
        doc.check_permission("read")
        return doc

    def company(self, name):
        if name not in self.allowed_companies:
            raise Denied("Company is not available")
        return name

    def project(self, data):
        if not self.allow_create_project:
            raise Denied("Cannot create Project")
        self.company(data["company"])
        self.read("Customer", data["customer"])
        doc = self.add("Project", f"PROJECT-{len(self.creates)}", company=data["company"],
                       customer=data["customer"], project_name=data["project_name"], status="Open")
        self.creates.append(doc)
        return {"name": doc.name}

    def task(self, project, data):
        if not self.allow_create_task:
            raise Denied("Cannot create Task")
        parent = self.read("Project", project)
        parent.check_permission("write")
        doc = self.add("Task", f"TASK-{len(self.creates)}", project=project,
                       subject=data["subject"], status=data["status"])
        self.creates.append(doc)
        return {"name": doc.name}


class HandoverServiceTests(unittest.TestCase):
    def setUp(self):
        self.store = Boundary()
        path = Path(__file__).resolve().parents[1] / "esafe_project_manager" / "integrations.py"
        spec = importlib.util.spec_from_file_location("esafe_handover_service_under_test", path)
        self.service = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"frappe": self.store.frappe}), patch.object(
            esafe_project_manager, "api", self.store.api, create=True
        ):
            spec.loader.exec_module(self.service)
        self.project_data = {"project_name": "Reviewed delivery", "company": "ESAFE", "customer": "Customer A"}

    def deal(self, **changes):
        args = {"name": "DEAL-1", "modified": self.store.docs["CRM Deal", "DEAL-1"].modified,
                "data": self.project_data, "approved": True}
        args.update(changes)
        return self.service.convert_deal(**args)

    def ticket(self, **changes):
        args = {"name": "1042", "modified": self.store.docs["HD Ticket", "1042"].modified,
                "project": "P-A", "data": {"subject": "Investigate gaps", "status": "Completed"}, "approved": True}
        args.update(changes)
        return self.service.convert_ticket(**args)

    def test_deal_retry_returns_one_project_even_after_source_reopens(self):
        first = self.deal()
        self.store.docs["CRM Deal", "DEAL-1"].status = "Lost"
        second = self.deal(modified="stale")
        self.assertEqual(first["project"], second["project"])
        self.assertTrue(second["already_linked"])
        self.assertEqual(len(self.store.creates), 1)
        self.assertIn(("CRM Deal", "DEAL-1"), self.store.locks)

    def test_lost_deal_and_stale_source_create_no_records(self):
        with self.assertRaises(Stale):
            self.deal(modified="old revision")
        self.store.docs["CRM Deal", "DEAL-1"].status = "Lost"
        with self.assertRaisesRegex(ValidationError, "classified as Won"):
            self.deal()
        self.assertFalse(self.store.creates)

    def test_confirmation_source_write_and_destination_create_are_required(self):
        with self.assertRaises(ValidationError):
            self.deal(approved=False)
        source = self.store.docs["CRM Deal", "DEAL-1"]
        source.perms.remove("write")
        with self.assertRaises(Denied):
            self.deal()
        source.perms.add("write")
        self.store.allow_create_project = False
        with self.assertRaises(Denied):
            self.deal()
        self.assertFalse(self.store.creates)

    def test_customer_mismatch_and_company_restriction_create_no_records(self):
        with self.assertRaisesRegex(ValidationError, "does not match"):
            self.deal(data={**self.project_data, "customer": "Customer B"})
        with self.assertRaises(Denied):
            self.deal(data={**self.project_data, "company": "Private"})
        with self.assertRaises(ValidationError):
            self.ticket(project="P-B")
        with self.assertRaises(Denied):
            self.ticket(project="P-PRIVATE")
        self.assertFalse(self.store.creates)

    def test_ticket_retry_keeps_status_sla_and_revision_unchanged(self):
        source = self.store.docs["HD Ticket", "1042"]
        source.resolution_by = "2026-12-12 12:00:00"
        snapshot = source.as_dict()
        first = self.ticket()
        second = self.ticket()
        self.assertEqual(first["target_name"], second["target_name"])
        self.assertEqual(len(self.store.creates), 1)
        self.assertEqual(self.store.creates[0].status, "Open")
        self.assertEqual(snapshot, source.as_dict())

    def test_merged_closed_and_completed_project_are_rejected(self):
        source = self.store.docs["HD Ticket", "1042"]
        source.is_merged = 1
        with self.assertRaisesRegex(ValidationError, "Merged"):
            self.ticket()
        source.is_merged, source.status = 0, "Closed"
        with self.assertRaisesRegex(ValidationError, "Reopen"):
            self.ticket()
        source.status = "Open"
        self.store.docs["Project", "P-A"].status = "Completed"
        with self.assertRaisesRegex(ValidationError, "open delivery project"):
            self.ticket()
        self.assertFalse(self.store.creates)

    def test_retry_does_not_disclose_restricted_or_missing_target_names(self):
        result = self.deal()
        self.store.docs["Project", result["target_name"]].perms.clear()
        with self.assertRaisesRegex(Denied, "unavailable to your account") as error:
            self.deal()
        self.assertNotIn(result["target_name"], str(error.exception))
        detail = self.service.source_detail("deal", "DEAL-1")
        self.assertEqual(detail["link"], {"restricted": True})
        self.assertEqual(len(self.store.creates), 1)

    def test_backlinks_require_read_access_to_both_records_and_show_live_progress(self):
        result = self.ticket()
        self.store.docs["Task", result["target_name"]].status = "Completed"
        links = self.service.target_links("Project", "P-A")
        self.assertEqual(links[0]["status"], "Completed")
        self.assertEqual(links[0]["source_status"], "Open")
        self.store.docs["HD Ticket", "1042"].perms.clear()
        self.assertEqual(self.service.target_links("Project", "P-A"), [])

    def test_field_level_private_content_is_not_returned_in_review(self):
        self.store.hidden["HD Ticket"] = ["description", "customer"]
        detail = self.service.source_detail("ticket", "1042")
        self.assertEqual(detail["description"], "")
        self.assertIsNone(detail["customer_label"])
        self.assertIsNone(detail["suggested_customer"])
        self.assertFalse(detail["can_convert"])
        self.store.hidden.clear()
        self.store.hidden["HD Customer"] = ["erpnext_customer"]
        detail = self.service.source_detail("ticket", "1042")
        self.assertIsNone(detail["suggested_customer"])
        self.assertFalse(detail["can_convert"])

    def test_optional_apps_are_not_required_for_capability_check(self):
        self.store.apps = ["erpnext"]
        result = self.service.capabilities()
        self.assertFalse(result["deal"]["available"])
        self.assertFalse(result["ticket"]["installed"])
        with self.assertRaises(ValidationError):
            self.deal()

    def test_remote_crm_customer_ids_are_never_treated_as_local_mappings(self):
        self.store.crm_remote = True
        self.store.customer_link_field = True
        self.store.docs["Customer", "Customer A"].crm_deal = "DEAL-1"
        detail = self.service.source_detail("deal", "DEAL-1")
        self.assertIsNone(detail["suggested_customer"])

    def test_unauthorized_esafe_user_is_stopped_before_source_reads(self):
        self.store.allow_access = False
        with self.assertRaises(Denied):
            self.service.capabilities()
        with self.assertRaises(Denied):
            self.ticket()
        self.assertFalse(self.store.locks)

    def test_native_rename_and_reused_old_name_do_not_duplicate_or_misidentify_work(self):
        first = self.deal()
        source = self.store.docs.pop(("CRM Deal", "DEAL-1"))
        source.name = "DEAL-RENAMED"
        self.store.docs["CRM Deal", source.name] = source
        # Frappe rename updates Dynamic Link source_name; the fingerprint is historical.
        ledger = self.service._existing("deal", "DEAL-1")
        ledger.source_name = source.name
        renamed = self.service.convert_deal(source.name, "stale retry", {}, True)
        self.assertEqual(renamed["target_name"], first["target_name"])
        self.store.add("CRM Deal", "DEAL-1", status="Contract signed", organization="New client",
                       erpnext_customer="Customer A")
        reused = self.deal(data={**self.project_data, "project_name": "Separate delivery"})
        self.assertNotEqual(reused["target_name"], first["target_name"])
        self.assertEqual(len(self.store.creates), 2)
