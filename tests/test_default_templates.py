import json
from pathlib import Path
import unittest
from esafe_project_manager.planning import template_plan, validate_plan

class DefaultTemplateTests(unittest.TestCase):
    def test_all_categories_produce_valid_plans(self):
        catalog = json.loads((Path(__file__).parents[1] / "esafe_project_manager/default_templates.json").read_text())
        self.assertEqual(len(catalog), 6)
        for item in catalog:
            with self.subTest(template=item["id"]):
                plan = template_plan(item["title"], "2026-12-28", item["id"])
                self.assertEqual(validate_plan(plan), plan)
                self.assertEqual(len(plan["tasks"]), 8)
                self.assertEqual(plan["tasks"][0]["title"], item["tasks"][0]["title"])
                self.assertEqual(plan["tasks"][-1]["due_date"], "2027-01-12")

    def test_unknown_template_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unknown project template"):
            template_plan("Example project", "2026-12-28", "missing")
