"""OAuth and sync behavior with mocked HTTP/Frappe, never a live Google account."""
import base64
from contextlib import nullcontext
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

from esafe_project_manager.calendar_rules import event_id, event_payload


class Row(dict):
    __getattr__ = dict.get
    __setattr__ = dict.__setitem__


class Denied(Exception):
    pass


class Missing(Exception):
    pass


class CalendarRules(unittest.TestCase):
    def test_inclusive_task_dates_become_exclusive_calendar_end(self):
        value = event_payload(dict(name="TASK / &1", subject="Inspection", status="Open",
            exp_start_date="2026-12-30", exp_end_date="2027-01-02", description="Private customer notes"), "https://erp.example")
        self.assertEqual(value["start"], {"date": "2026-12-30"})
        self.assertEqual(value["end"], {"date": "2027-01-03"})
        self.assertIn("TASK%20%2F%20%261", value["description"])
        self.assertNotIn("Private customer notes", json.dumps(value))
        self.assertEqual(value["visibility"], "private")
        self.assertNotIn("attendees", value)

    def test_due_only_start_only_and_completed(self):
        for field in ("exp_start_date", "exp_end_date"):
            payload = event_payload(dict(name="T", subject="Done", status="Completed", **{field: "2026-12-31"}), "https://erp.example")
            self.assertEqual(payload["end"]["date"], "2027-01-01")
            self.assertIn("Completed", payload["summary"])

    def test_no_dates_invalid_dates_and_reversed_dates_are_rejected(self):
        for values in ({}, {"exp_end_date": "2026-02-30"}, {"exp_start_date": "2027-01-01", "exp_end_date": "2026-12-31"}):
            with self.assertRaises(ValueError):
                event_payload(dict(name="T", **values), "https://erp.example")

    def test_stable_ids_and_fresh_link_ids_after_removal(self):
        self.assertEqual(event_id("link1"), event_id("link1"))
        self.assertNotEqual(event_id("link1"), event_id("link2"))
        self.assertRegex(event_id("link1"), "^[0-9a-v]{5,1024}$")


class CalendarFlow(unittest.TestCase):
    def setUp(self):
        self.frappe = types.ModuleType("frappe")
        f = self.frappe
        f.session = Row(user="member@example.test", sid="browser-session")
        f.local = Row(response={})
        f.flags = Row(in_install=False, in_migrate=False)
        f.PermissionError, f.DoesNotExistError = Denied, Missing
        f.whitelist = lambda **kwargs: lambda fn: fn
        f.get_roles = lambda: ["Projects User"]
        f.parse_json = json.loads
        f.clear_messages = Mock()
        f.throw = lambda msg: self.throw(msg)
        self.cache = {}
        f.cache = Row(set_value=lambda key, value, **kw: self.cache.update({key: value}),
            get_value=lambda key: self.cache.get(key), delete_value=lambda key: self.cache.pop(key, None),
            lock=lambda *a, **kw: nullcontext())
        self.settings = Row(enable_google_calendar=1, google_client_id="client-id", google_client_secret="stored-secret")
        self.settings.get_password = lambda *a, **kw: "client-secret"
        f.get_single = lambda dt: self.settings
        self.conn = Row(name="C", user=f.session.user, enabled=1, google_subject="google-sub", google_email="personal@example.test")
        self.conn.get_password = lambda *a, **kw: "refresh-secret"
        self.conn.save = Mock()
        self.links, self.updates, self.deleted = [], [], []
        f.db = Row(get_value=self.get_value, sql=Mock(), commit=Mock(),
            set_value=lambda dt, name, *values: self.updates.append((dt, name, values)),
            get_single_value=lambda *a: self.settings.enable_google_calendar)
        f.get_doc = lambda dt, name=None: self.conn if dt == "ESAFE Calendar Connection" else self.new_link(dt)
        f.get_all = self.get_all
        f.delete_doc = lambda dt, name, **kw: self.deleted.append((dt, name))
        f.enqueue = Mock()
        f.set_user = lambda user: setattr(f.session, "user", user)
        utils = types.ModuleType("frappe.utils")
        utils.get_url = lambda: "https://erp.example"
        utils.now_datetime = lambda: "2026-12-14 12:00:00"
        api = types.ModuleType("esafe_project_manager.api")
        api.require_access = self.require_access
        api._read = self.read_task
        requests = types.ModuleType("requests")
        requests.request = Mock()
        requests.RequestException = type("RequestException", (Exception,), {})
        self.requests = requests
        self.permission_reads = []
        self.denied = set()
        self.mods = patch.dict(sys.modules, {"frappe": f, "frappe.utils": utils,
            "requests": requests, "esafe_project_manager.api": api})
        self.mods.start()
        spec = importlib.util.spec_from_file_location("calendar_under_test", Path(__file__).resolve().parents[1] / "esafe_project_manager" / "calendar.py")
        self.api = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.api)

    def tearDown(self):
        self.mods.stop()

    @staticmethod
    def throw(message):
        raise ValueError(message)

    def require_access(self):
        if self.frappe.session.user == "Guest":
            raise Denied("Projects role required")

    def read_task(self, dt, name):
        self.assertEqual(dt, "Task")
        self.permission_reads.append((self.frappe.session.user, name))
        if name in self.denied:
            raise Denied("Sensitive internal permission error")
        return Row(name=name, subject="Inspection", status="Open", exp_end_date="2026-12-31")

    def get_value(self, dt, filters, field):
        if dt == "User":
            return True
        if dt == "ESAFE Calendar Connection":
            self.assertEqual(filters, {"user": self.frappe.session.user})
            return self.conn.name if self.conn.user == self.frappe.session.user else None
        if isinstance(filters, str):
            return next((r.get(field) for r in self.links if r.name == filters), None)
        for link in self.links:
            if all(link[k] == v for k, v in filters.items()):
                return link.name

    def get_all(self, dt, filters=None, pluck=None, **kw):
        self.assertEqual(dt, "ESAFE Calendar Task")
        self.assertEqual(filters["connection"], self.conn.name)
        rows = [r for r in self.links if r.connection == filters["connection"]]
        return [r[pluck] for r in rows] if pluck else rows

    def new_link(self, values):
        def insert(**kw):
            row = Row(name="L" + str(len(self.links)), **{k: v for k, v in values.items() if k != "doctype"})
            self.links.append(row)
            return row
        return Row(insert=insert)

    @staticmethod
    def response(code, value=None):
        return Row(status_code=code, json=lambda: value)

    def test_oauth_state_is_session_bound_single_use_and_pkce(self):
        url = self.api.connect()["url"]
        args = parse_qs(urlparse(url).query)
        saved = next(iter(self.cache.values()))
        challenge = base64.urlsafe_b64encode(hashlib.sha256(saved["verifier"].encode()).digest()).decode().rstrip("=")
        self.assertEqual(args["code_challenge"], [challenge])
        self.assertEqual(args["code_challenge_method"], ["S256"])
        self.assertNotIn("client-secret", url)
        self.frappe.session.sid = "another-session"
        with self.assertRaisesRegex(ValueError, "another session"):
            self.api.oauth_callback(state=args["state"][0], error="access_denied")
        self.assertEqual(len(self.cache), 1)
        self.frappe.session.sid = "browser-session"
        self.api.oauth_callback(state=args["state"][0], error="access_denied")
        self.assertEqual(len(self.cache), 0)
        with self.assertRaises(ValueError):
            self.api.oauth_callback(state=args["state"][0], code="replayed-code")
        self.requests.request.assert_not_called()

    def test_callback_stores_tokens_server_side_and_rejects_another_account(self):
        def attempt(subject):
            state = parse_qs(urlparse(self.api.connect()["url"]).query)["state"][0]
            self.requests.request.side_effect = [self.response(200, {"scope": self.api.SCOPES,
                "access_token": "secret-access", "refresh_token": "new-refresh"}),
                self.response(200, {"sub": subject, "email": "me@example.test", "email_verified": True})]
            self.api.oauth_callback(state=state, code="google-code")
        attempt("google-sub")
        self.assertEqual(self.conn.refresh_token, "new-refresh")
        self.assertNotIn("refresh", json.dumps(self.frappe.local.response))
        self.conn.save.assert_called_once_with(ignore_permissions=True)
        with self.assertRaisesRegex(ValueError, "different Google account"):
            attempt("other-google-sub")

    def test_insufficient_consent_does_not_store_credentials(self):
        state = parse_qs(urlparse(self.api.connect()["url"]).query)["state"][0]
        self.requests.request.return_value = self.response(200, {"scope": "openid", "refresh_token": "secret"})
        with self.assertRaisesRegex(ValueError, "permission was not granted"):
            self.api.oauth_callback(state=state, code="code")
        self.conn.save.assert_not_called()

    def test_status_has_no_credentials_and_requires_projects_role(self):
        result = self.api.status()
        self.assertTrue(result["connected"])
        self.assertNotIn("secret", json.dumps(result))
        self.frappe.session.user = "Guest"
        for fn, args in ((self.api.status, {}), (self.api.connect, {}), (self.api.disconnect, {}),
                         (self.api.link_tasks, {"tasks": ["T"]}), (self.api.task_status, {"tasks": ["T"]}),
                         (self.api.linked_tasks, {}), (self.api.sync_now, {}), (self.api.unlink_task, {"task": "T"})):
            with self.assertRaises(Denied):
                fn(**args)

    def test_link_permissions_are_checked_before_any_writes_and_duplicates_deduped(self):
        self.denied.add("PRIVATE")
        with self.assertRaises(Denied):
            self.api.link_tasks(["T", "PRIVATE"])
        self.assertEqual(self.links, [])
        self.api.link_tasks(["T", "T"])
        self.api.link_tasks(["T"])
        self.assertEqual(len(self.links), 1)
        self.assertTrue(self.frappe.enqueue.call_args.kwargs["enqueue_after_commit"])
        self.frappe.session.user = "other@example.test"
        self.assertEqual(self.api.task_status(["T"]), [])

    def test_oversized_batches_and_inaccessible_task_metadata_are_rejected(self):
        for tasks in ([], ["T"] * 51, {"task": "T"}, [None]):
            with self.assertRaises(ValueError):
                self.api.link_tasks(tasks)
        self.denied.add("PRIVATE")
        with self.assertRaises(Denied):
            self.api.task_status(["PRIVATE"])

    def test_insert_retry_uses_same_id_after_remote_success_local_failure(self):
        self.requests.request.side_effect = [self.response(404), self.response(409),
            self.response(200, {"etag": "version1", "extendedProperties": {"private": {"esafe_link": "L", "esafe_task": "OLD-TASK-NAME"}}}),
            self.response(200, {"id": "saved"})]
        link = Row(name="L", task="T")
        self.api._sync_event("access-secret", link, {"summary": "Changed"})
        calls = self.requests.request.call_args_list
        self.assertEqual(calls[1].kwargs["json"]["id"], event_id("L"))
        self.assertEqual(calls[-1].args[0], "PATCH")
        self.assertEqual(calls[-1].kwargs["headers"]["If-Match"], "version1")
        self.assertEqual(calls[-1].kwargs["params"]["sendUpdates"], "none")
        self.assertNotIn("attendees", calls[-1].kwargs["json"])

    def test_worker_does_not_sync_a_deleted_task_name_reused_for_another_record(self):
        self.links = [Row(name="L1", task="T", connection="C", task_created_on="2020-01-01 10:00:00")]
        with patch.object(self.api, "_token") as token:
            self.api.sync_connection("C")
        token.assert_not_called()
        self.assertIn("name reused", self.updates[0][2][0]["last_error"])

    def test_unrelated_google_event_is_never_overwritten(self):
        self.requests.request.return_value = self.response(200, {"id": "other", "summary": "Personal appointment"})
        with self.assertRaises(self.api.CalendarError):
            self.api._sync_event("token", Row(name="L", task="T"), {"summary": "Changed"})
        self.assertEqual(self.requests.request.call_count, 1)

    def test_worker_reads_as_owner_pauses_revoked_tasks_and_restores_session(self):
        self.links = [Row(name="L1", task="PRIVATE", connection="C"), Row(name="L2", task="T", connection="C")]
        self.denied.add("PRIVATE")
        self.frappe.session.user = "Administrator"
        with patch.object(self.api, "_token", return_value="secret"), patch.object(self.api, "_sync_event") as sync:
            self.api.sync_connection("C")
        self.assertEqual(self.frappe.session.user, "Administrator")
        self.assertEqual(self.permission_reads, [(self.conn.user, "PRIVATE"), (self.conn.user, "T")])
        self.assertEqual(sync.call_count, 1)
        self.assertEqual(self.updates[0][2][0]["sync_status"], "Paused")
        self.assertNotIn("Sensitive internal", str(self.updates))

    def test_worker_skips_unchanged_payload_and_bounds_job_size(self):
        from esafe_project_manager.calendar_rules import payload_hash
        self.links = [Row(name=f"L{i:02}", task="T", connection="C", sync_status="Synced",
            synced_hash=payload_hash(event_payload(self.read_task("Task", "T"), "https://erp.example"))) for i in range(11)]
        self.requests.request.reset_mock()
        self.api.sync_connection("C")
        self.requests.request.assert_not_called()
        self.assertEqual(self.frappe.enqueue.call_args.kwargs["start_after"], "L09")

    def test_disconnect_only_deletes_current_users_local_links_without_external_request(self):
        self.links = [Row(name="L", task="T", connection="C")]
        self.api.disconnect()
        self.assertEqual(self.deleted, [("ESAFE Calendar Task", "L"), ("ESAFE Calendar Connection", "C")])
        self.requests.request.assert_not_called()

    def test_unlink_remote_failure_keeps_link_for_retry(self):
        self.links = [Row(name="L", task="T", connection="C")]
        self.requests.request.return_value = self.response(500, {"token": "sensitive-upstream"})
        with patch.object(self.api, "_token", return_value="secret"):
            with self.assertRaisesRegex(ValueError, "could not be removed"):
                self.api.unlink_task("T")
            self.assertEqual(self.deleted, [])
            self.requests.request.return_value = self.response(410)
            self.api.unlink_task("T")
            self.assertEqual(self.deleted, [("ESAFE Calendar Task", "L")])

    def test_network_errors_do_not_expose_tokens(self):
        self.requests.request.side_effect = self.requests.RequestException("Authorization: secret-refresh")
        with self.assertRaises(self.api.CalendarError) as caught:
            self.api._request("POST", self.api.TOKEN_URL, data={"refresh_token": "secret-refresh"})
        self.assertNotIn("secret-refresh", str(caught.exception))
