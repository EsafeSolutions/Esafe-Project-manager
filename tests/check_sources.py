"""Parse Python and DocType schemas without importing Frappe."""
import ast
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
count = 0
for path in (root / "esafe_project_manager").rglob("*.py"):
    ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    count += 1
for path in (root / "esafe_project_manager").rglob("*.json"):
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and data.get("doctype") == "DocType":
        fields = {row["fieldname"] for row in data["fields"]}
        assert set(data["field_order"]) == fields, path
        assert data["module"] == "ESAFE Project Manager", path
        assert path.with_suffix('.py').exists(), f"Missing DocType controller: {path}"
print(f"Parsed {count} Python files and checked all DocType field orders.")
