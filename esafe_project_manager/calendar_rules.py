"""Pure task-to-calendar mapping. Calendar entries are all-day task spans."""
from datetime import date, timedelta
import hashlib
import json
from urllib.parse import quote


def event_id(link_name):
    # Google IDs accept lowercase base32hex; hex is a valid subset.
    return "e" + hashlib.sha256(link_name.encode()).hexdigest()


def event_payload(task, site_url):
    start = task.get("exp_start_date") or task.get("exp_end_date")
    end = task.get("exp_end_date") or start
    try:
        start, end = date.fromisoformat(str(start)[:10]), date.fromisoformat(str(end)[:10])
        if end < start:
            raise ValueError
        exclusive_end = end + timedelta(days=1)
    except (ValueError, TypeError, OverflowError):
        raise ValueError("Set valid task start/due dates before adding it to Google Calendar.") from None
    label = task.get("status") or "Open"
    return {
        "summary": f"[{label}] {task.get('subject') or task['name']}",
        "description": "ESAFE task: " + task["name"] + "\n" + site_url.rstrip("/")
            + "/app/task/" + quote(task["name"], safe=""),
        "start": {"date": start.isoformat()},
        "end": {"date": exclusive_end.isoformat()},
        "visibility": "private",
        "transparency": "transparent",
        "extendedProperties": {"private": {"esafe_task": task["name"]}},
    }


def payload_hash(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
