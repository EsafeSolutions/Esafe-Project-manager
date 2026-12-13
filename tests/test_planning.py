"""Run with python -m unittest discover -s tests. No Frappe dependency required."""
import copy
import unittest
from esafe_project_manager.planning import template_plan, validate_plan


class PlanningTests(unittest.TestCase):
    def setUp(self):
        self.plan = template_plan("Install a warehouse CCTV system", "2026-12-10")

    def test_template_is_explicit_and_handles_year_boundary(self):
        plan = template_plan("Install network", "2026-12-28")
        self.assertIn("not AI generated", plan["assumptions"][0])
        self.assertEqual(plan["tasks"][-1]["due_date"], "2027-01-08")

    def test_unknown_dependency_cannot_create_dangling_task_links(self):
        self.plan["tasks"][0]["depends_on"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "unknown"):
            validate_plan(self.plan)

    def test_cycle_is_rejected_before_application(self):
        self.plan["tasks"][0]["depends_on"] = ["t6"]
        with self.assertRaisesRegex(ValueError, "cycle"):
            validate_plan(self.plan)

    def test_overlapping_prerequisite_is_rejected(self):
        self.plan["tasks"][1]["start_date"] = "2026-12-10"
        with self.assertRaisesRegex(ValueError, "prerequisite"):
            validate_plan(self.plan)

    def test_duplicate_ids_are_rejected(self):
        self.plan["tasks"][1]["id"] = "t1"
        with self.assertRaisesRegex(ValueError, "unique"):
            validate_plan(self.plan)

    def test_nonfinite_and_boolean_effort_are_rejected(self):
        for bad in (float("nan"), float("inf"), -1, True, "8"):
            with self.subTest(bad=bad):
                plan = copy.deepcopy(self.plan)
                plan["tasks"][0]["hours"] = bad
                with self.assertRaises(ValueError):
                    validate_plan(plan)

    def test_invalid_and_reversed_dates_are_rejected(self):
        for bad in ("2026-02-30", "2026-12-01", "invalid"):
            with self.subTest(bad=bad):
                self.plan["tasks"][0]["due_date"] = bad
                with self.assertRaises(ValueError):
                    validate_plan(self.plan)

    def test_oversized_plan_and_blank_task_are_rejected(self):
        plan = copy.deepcopy(self.plan)
        plan["tasks"] *= 14
        with self.assertRaisesRegex(ValueError, "80"):
            validate_plan(plan)
        self.plan["tasks"][0]["title"] = " "
        with self.assertRaisesRegex(ValueError, "required"):
            validate_plan(self.plan)

    def test_out_of_order_tasks_can_reference_a_later_array_item(self):
        self.plan["tasks"].reverse()
        self.assertEqual(len(validate_plan(self.plan)["tasks"]), 6)


if __name__ == "__main__":
    unittest.main()
