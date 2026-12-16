"""Pure planning rules, reusable without a Frappe installation."""
from datetime import date, timedelta
import json
from pathlib import Path
import math
import re

STATUSES = ("Open", "Working", "Pending Review", "Overdue", "Template", "Completed", "Cancelled")
PRIORITIES = ("Low", "Medium", "High", "Urgent")


def text(value, label, maximum=5000, required=False):
    if not isinstance(value, str) or len(value.strip()) > maximum:
        raise ValueError(f"{label} must be text of at most {maximum} characters.")
    value = value.strip()
    if required and not value:
        raise ValueError(f"{label} is required.")
    return value


def validate_plan(plan):
    if not isinstance(plan, dict):
        raise ValueError("A plan must be an object.")
    title = text(plan.get("title"), "Project title", 140, True)
    summary = text(plan.get("summary", ""), "Summary")
    start = iso_date(plan.get("start_date", ""))
    assumptions = plan.get("assumptions", [])
    if not isinstance(assumptions, list) or len(assumptions) > 20:
        raise ValueError("Provide at most 20 assumptions.")
    assumptions = [text(item, "Assumption", 500, True) for item in assumptions]
    rows = plan.get("tasks")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 80:
        raise ValueError("A plan needs between 1 and 80 tasks.")
    tasks, ids = [], set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each task must be an object.")
        key = text(row.get("id"), "Task ID", 40, True)
        if key in ids:
            raise ValueError("Task IDs must be unique.")
        ids.add(key)
        hours = row.get("hours", 1)
        if isinstance(hours, bool) or not isinstance(hours, (float, int)) or not math.isfinite(hours) or not 0 <= hours <= 10000:
            raise ValueError("Task hours must be a finite number between 0 and 10000.")
        begin = iso_date(row.get("start_date", ""))
        end = iso_date(row.get("due_date", ""))
        if begin < start or end < begin:
            raise ValueError("Task dates must follow the project start and end after they start.")
        dependencies = row.get("depends_on", [])
        if not isinstance(dependencies, list) or not all(isinstance(dep, str) for dep in dependencies):
            raise ValueError("Dependencies must be task IDs.")
        if len(set(dependencies)) != len(dependencies):
            raise ValueError("Duplicate dependencies are not allowed.")
        tasks.append({"id": key, "title": text(row.get("title"), "Task title", 140, True),
                      "section": text(row.get("section", "Delivery"), "Section", 100, True),
                      "hours": hours, "start_date": begin.isoformat(), "due_date": end.isoformat(),
                      "depends_on": dependencies})
    by_id = {row["id"]: row for row in tasks}
    visiting, visited = set(), set()

    def visit(key):
        if key in visiting:
            raise ValueError("Task dependencies contain a cycle.")
        if key in visited:
            return
        visiting.add(key)
        for dep in by_id[key]["depends_on"]:
            if dep not in ids:
                raise ValueError("A dependency references an unknown task.")
            visit(dep)
            if by_id[dep]["due_date"] > by_id[key]["start_date"]:
                raise ValueError("A dependent task starts before its prerequisite finishes.")
        visiting.remove(key)
        visited.add(key)

    for key in ids:
        visit(key)
    return {"title": title, "summary": summary, "start_date": start.isoformat(),
            "assumptions": assumptions, "tasks": tasks}


def template_plan(brief, start_date, template_id=""):
    """Transparent non-AI fallback; never presented as model output."""
    brief = text(brief, "Brief", 12000, True)
    start = iso_date(start_date)
    titles = [("Discovery", "Confirm scope and acceptance criteria", 4),
              ("Discovery", "Survey requirements and dependencies", 8),
              ("Planning", "Approve delivery plan and resources", 4),
              ("Delivery", "Execute the agreed deliverables", 24),
              ("Review", "Test deliverables and record evidence", 8),
              ("Handover", "Obtain acceptance and hand over", 4)]
    if template_id:
        catalog = json.loads(Path(__file__).with_name("default_templates.json").read_text())
        selected = next((item for item in catalog if item["id"] == template_id), None)
        if selected is None:
            raise ValueError("Unknown project template.")
        titles = [(row["section"], row["title"], row["hours"]) for row in selected["tasks"]]
    rows = []
    for index, (section, title, hours) in enumerate(titles):
        rows.append({"id": f"t{index + 1}", "section": section, "title": title, "hours": hours,
                     "start_date": (start + timedelta(days=index * 2)).isoformat(),
                     "due_date": (start + timedelta(days=index * 2 + 1)).isoformat(),
                     "depends_on": [f"t{index}"] if index else []})
    return validate_plan({"title": brief.splitlines()[0][:140], "summary": brief[:5000],
                          "start_date": start.isoformat(), "tasks": rows,
                          "assumptions": ["Template draft, not AI generated. Replace generic deliverables with your actual scope.",
                                          "Effort and dates are placeholders for review; holidays and capacity are not calculated."]})


def iso_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Dates must use YYYY-MM-DD.")
    return date.fromisoformat(value)


PLAN_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "title": {"type": "string"}, "summary": {"type": "string"},
        "start_date": {"type": "string"},
        "assumptions": {"type": "array", "items": {"type": "string"}},
        "tasks": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {"id": {"type": "string"}, "title": {"type": "string"},
                           "section": {"type": "string"}, "hours": {"type": "number"},
                           "start_date": {"type": "string"}, "due_date": {"type": "string"},
                           "depends_on": {"type": "array", "items": {"type": "string"}}},
            "required": ["id", "title", "section", "hours", "start_date", "due_date", "depends_on"],
        }},
    },
    "required": ["title", "summary", "start_date", "assumptions", "tasks"],
}
