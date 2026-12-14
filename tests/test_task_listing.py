"""Task endpoint behavior at a permission-filtered Frappe boundary, not a database test."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch


class ValidationError(Exception):
    pass


class Denied(Exception):
    pass


class TaskListing(unittest.TestCase):
    def setUp(self):
        self.user = "member@example.test"
        self.native_allowed = True
        self.queries = []
        self.tasks = []
        self.todos = []
        self.readable_projects = {"P"}
        self.roles = ["Projects User"]
        self.frappe = types.ModuleType("frappe")
        self.frappe.session = types.SimpleNamespace(user=self.user)
        self.frappe.PermissionError = Denied
        self.frappe._ = lambda x: x
        self.frappe.whitelist = lambda **kwargs: lambda f: f
        self.frappe.get_roles = lambda: self.roles
        self.frappe.throw = self.throw
        self.frappe.clear_messages = lambda: None
        self.frappe.has_permission = lambda dt, action: self.native_allowed if dt == "ToDo" else True
        self.frappe.get_list = self.get_list
        self.frappe.get_doc = self.get_doc
        utils = types.ModuleType("frappe.utils")
        utils.cint = lambda x: int(x or 0)
        utils.getdate = lambda x: x
        utils.strip_html = lambda x: x
        self.modules = patch.dict(sys.modules, {"frappe": self.frappe, "frappe.utils": utils})
        self.modules.start()
        path = Path(__file__).resolve().parents[1] / "esafe_project_manager" / "api.py"
        spec = importlib.util.spec_from_file_location("esafe_tasks_under_test", path)
        self.api = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.api)

    def tearDown(self):
        self.modules.stop()

    @staticmethod
    def throw(message, exception=ValidationError):
        raise exception(message)

    def task(self, name, **values):
        row = dict(name=name, subject=name, project="P", status="Open", description="", esafe_owner=None, visible=True)
        row.update(values)
        self.tasks.append(row)
        return row

    def assign(self, task, status="Open", user=None, reference_type="Task", visible=True):
        self.todos.append(dict(reference_name=task, reference_type=reference_type, allocated_to=user or self.user, status=status, visible=visible))

    @staticmethod
    def match(row, field, condition):
        value = row.get(field)
        if not isinstance(condition, list):
            return value == condition
        op, expected = condition
        if op == "in":
            return value in expected
        if op == "not in":
            return value not in expected
        if op == "like":
            return expected.strip("%").lower() in (value or "").lower()
        if op == "=":
            return value == expected
        raise AssertionError(op)

    def get_list(self, dt, filters=None, or_filters=None, fields=None, pluck=None, limit_start=0, limit_page_length=20, **options):
        self.queries.append((dt, filters, or_filters, options))
        self.assertNotIn("ignore_permissions", options)
        rows = [r for r in (self.tasks if dt == "Task" else self.todos) if r["visible"]]
        rows = [r for r in rows if all(self.match(r, k, v) for k, v in (filters or {}).items())]
        if or_filters:
            rows = [r for r in rows if any(self.match(r, field, [op, val]) for field, op, val in or_filters)]
        rows = rows[limit_start:limit_start + limit_page_length] if limit_page_length else rows[limit_start:]
        if pluck:
            return [r.get(pluck) for r in rows]
        if dt == "ToDo":
            return [{key: r.get(key) for key in fields} for r in rows]
        return [{key: r.get(key) for key in fields} for r in rows]

    def get_doc(self, dt, name):
        self.assertEqual(dt, "Project")
        def check(action):
            if name not in self.readable_projects:
                raise Denied("Project denied")
        return types.SimpleNamespace(check_permission=check)

    def names(self, **filters):
        return [r["name"] for r in self.api.list_tasks(**filters)["tasks"]]

    def test_native_assignments_and_custom_ownership_are_combined_once(self):
        self.task("native"); self.assign("native"); self.assign("native")
        self.task("owned", esafe_owner=self.user); self.assign("owned")
        self.task("someone-else"); self.assign("someone-else", user="other@example.test")
        self.assertEqual(self.names(), ["native", "owned"])
        self.assertEqual([r["name"] for r in self.api.my_tasks()], ["native", "owned"])

    def test_assignment_does_not_grant_read_access(self):
        self.task("restricted", visible=False); self.assign("restricted")
        self.task("private-todo"); self.assign("private-todo", visible=False)
        self.assertEqual(self.names(), [])

    def test_closed_active_assignment_is_not_current_work(self):
        self.task("removed"); self.assign("removed", status="Closed")
        self.task("done", status="Completed"); self.assign("done", status="Closed")
        self.task("cancelled-todo"); self.assign("cancelled-todo", status="Cancelled")
        self.assertEqual(self.names(), [])
        self.assertEqual(self.names(include_completed=1), ["done"])

    def test_all_accessible_includes_legacy_unassigned_and_standalone(self):
        self.task("unassigned"); self.task("standalone", project=None); self.task("hidden", visible=False)
        rows = self.api.list_tasks(scope="all")["tasks"]
        self.assertEqual([r["name"] for r in rows], ["unassigned", "standalone"])
        self.assertEqual(rows[1]["project"], "")

    def test_project_search_and_pagination_are_server_side(self):
        for i in range(5):
            self.task(f"native-{i}")
        self.task("other", project="OTHER")
        first = self.api.list_tasks(scope="all", project="P", search="native", page_length=2)
        self.assertTrue(first["has_more"])
        self.assertEqual([r["name"] for r in first["tasks"]], ["native-0", "native-1"])
        self.assertEqual(self.names(scope="all", project="P", search="native", page_length=2, start=2), ["native-2", "native-3"])

    def test_todo_permission_denial_does_not_expand_scope(self):
        self.native_allowed = False
        self.task("assigned"); self.assign("assigned")
        self.task("owned", esafe_owner=self.user)
        result = self.api.list_tasks()
        self.assertFalse(result["native_assignments_available"])
        self.assertEqual([r["name"] for r in result["tasks"]], ["owned"])
        self.assertNotIn("ToDo", [q[0] for q in self.queries])

    def test_guest_and_restricted_project_cannot_query_tasks(self):
        with self.assertRaises(Denied):
            self.api.list_tasks(scope="all", project="PRIVATE")
        self.frappe.session.user = "Guest"
        with self.assertRaises(Denied):
            self.api.list_tasks(scope="all")

    def test_denied_todo_query_keeps_ownership_fallback(self):
        self.task("owned", esafe_owner=self.user)
        original=self.frappe.get_list
        def guarded(dt, **kwargs):
            if dt=="ToDo":
                raise Denied("Assignment query denied")
            return original(dt, **kwargs)
        self.frappe.get_list=guarded
        result=self.api.list_tasks()
        self.assertEqual([r["name"] for r in result["tasks"]], ["owned"])
        self.assertFalse(result["native_assignments_available"])

    def test_invalid_scope_pagination_and_search_are_rejected(self):
        for values in ({"scope": "everything"}, {"page_length": 501}, {"page_length": 0}, {"start": -1}, {"search": "a" * 201}):
            with self.assertRaises(ValidationError):
                self.api.list_tasks(**values)
