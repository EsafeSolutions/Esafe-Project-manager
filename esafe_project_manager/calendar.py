"""Personal, opt-in Google Calendar links. Credentials never leave the server.

Internal DocTypes have no generic REST access. Every public API scopes to the
session user; background jobs switch to that user before reading any Task.
"""
import base64
import hashlib
import secrets
from urllib.parse import urlencode

import frappe
import requests
from frappe.utils import get_url, now_datetime

from esafe_project_manager.api import require_access, _read
from esafe_project_manager.calendar_rules import event_id, event_payload, payload_hash

CONNECTION = "ESAFE Calendar Connection"
LINK = "ESAFE Calendar Task"
SCOPE = "https://www.googleapis.com/auth/calendar.events.owned"
SCOPES = SCOPE + " openid email"
TOKEN_URL = "https://oauth2.googleapis.com/token"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"


class CalendarError(Exception):
    """Safe message only: never include upstream bodies, request URLs or tokens."""


def _settings():
    settings = frappe.get_single("ESAFE Settings")
    secret = settings.get_password("google_client_secret", raise_exception=False)
    if not settings.enable_google_calendar or not settings.google_client_id or not secret:
        frappe.throw("Ask a System Manager to configure Google Calendar in ESAFE Settings.")
    if not get_url().startswith("https://"):
        frappe.throw("Google Calendar requires an HTTPS site URL.")
    return settings.google_client_id, secret


def redirect_uri():
    return get_url() + "/api/method/esafe_project_manager.calendar.oauth_callback"


def _connection(required=True):
    name = frappe.db.get_value(CONNECTION, {"user": frappe.session.user}, "name")
    doc = frappe.get_doc(CONNECTION, name) if name else None
    if required and (not doc or not doc.enabled):
        frappe.throw("Connect your personal Google Calendar first.")
    return doc


def _lock(name):
    frappe.db.sql("select name from `tabESAFE Calendar Connection` where name=%s for update", name)
    return frappe.get_doc(CONNECTION, name)


def _request(method, url, **kwargs):
    try:
        return requests.request(method, url, timeout=(5, 15), allow_redirects=False, **kwargs)
    except requests.RequestException:
        raise CalendarError("Google Calendar is unavailable. Try again later.") from None


def _json(response):
    if response.status_code not in (200, 201):
        if response.status_code in (401, 403):
            raise CalendarError("Google authorization failed. Reconnect your calendar or check the administrator setup.")
        raise CalendarError("Google Calendar could not complete this update. Try again or reconnect your calendar.")
    try:
        value = response.json()
        if not isinstance(value, dict):
            raise ValueError
        return value
    except ValueError:
        raise CalendarError("Google returned an invalid response. Try again later.") from None


@frappe.whitelist()
def status():
    require_access()
    settings = frappe.get_single("ESAFE Settings")
    doc = _connection(False)
    return {"configured": bool(settings.enable_google_calendar and settings.google_client_id
            and settings.google_client_secret), "connected": bool(doc and doc.enabled),
            "email": doc.google_email if doc else None,
            "can_manage_settings": "System Manager" in frappe.get_roles(),
            "redirect_uri": redirect_uri()}


@frappe.whitelist(methods=["POST"])
def connect():
    require_access()
    client_id, _ = _settings()
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    # State is session-bound, expires after ten minutes, and is consumed once.
    key = "esafe:google:state:" + hashlib.sha256(state.encode()).hexdigest()
    frappe.cache.set_value(key, {"user": frappe.session.user, "sid": frappe.session.sid,
        "verifier": verifier}, expires_in_sec=600)
    return {"url": "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri(), "response_type": "code",
        "scope": SCOPES, "state": state, "access_type": "offline", "prompt": "consent select_account",
        "code_challenge": challenge, "code_challenge_method": "S256"})}


@frappe.whitelist()
def oauth_callback(state=None, code=None, error=None):
    require_access()
    if not isinstance(state, str) or not 20 <= len(state) <= 200:
        frappe.throw("Invalid Google Calendar authorization. Start again from Tasks.")
    key = "esafe:google:state:" + hashlib.sha256(state.encode()).hexdigest()
    with frappe.cache.lock(key + ":lock", timeout=10):
        saved = frappe.cache.get_value(key)
        if not saved or saved["user"] != frappe.session.user or saved["sid"] != frappe.session.sid:
            frappe.throw("Google Calendar authorization expired or belongs to another session. Start again.")
        frappe.cache.delete_value(key)
    if error or not code:
        frappe.local.response.update(type="redirect", location="/esafe#/tasks?calendar=cancelled")
        return
    client_id, secret = _settings()
    try:
        token = _json(_request("POST", TOKEN_URL, data={"code": code, "client_id": client_id,
            "client_secret": secret, "redirect_uri": redirect_uri(), "grant_type": "authorization_code",
            "code_verifier": saved["verifier"]}))
        if SCOPE not in token.get("scope", "").split() or not token.get("refresh_token") or not token.get("access_token"):
            raise CalendarError("Calendar permission was not granted. Connect again and allow calendar access.")
        identity = _json(_request("GET", "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": "Bearer " + token["access_token"]}))
        if not identity.get("sub") or not identity.get("email") or not identity.get("email_verified"):
            raise CalendarError("Google could not verify the selected account.")
    except CalendarError as exc:
        frappe.throw(str(exc))
    # Serialize connect/reconnect with sync/disconnect, including the first connection.
    with frappe.cache.lock("esafe:google:user:" + hashlib.sha256(frappe.session.user.encode()).hexdigest(), timeout=60):
        doc = _connection(False)
        if doc:
            doc = _lock(doc.name)
            if doc.google_subject != identity["sub"]:
                frappe.throw("Disconnect the current calendar before connecting a different Google account.")
        else:
            doc = frappe.new_doc(CONNECTION)
            doc.user = frappe.session.user
        doc.google_subject, doc.google_email = identity["sub"], identity["email"]
        doc.refresh_token, doc.enabled = token["refresh_token"], 1
        doc.save(ignore_permissions=True)
    # Callback is GET; explicitly persist only after successful state/token validation.
    frappe.db.commit()
    frappe.local.response.update(type="redirect", location="/esafe#/tasks?calendar=connected")


def _token(doc):
    client_id, secret = _settings()
    data = _json(_request("POST", TOKEN_URL, data={"client_id": client_id, "client_secret": secret,
        "refresh_token": doc.get_password("refresh_token"), "grant_type": "refresh_token"}))
    if not data.get("access_token"):
        raise CalendarError("Reconnect your Google Calendar to continue syncing.")
    return data["access_token"]


@frappe.whitelist()
def task_status(tasks):
    require_access()
    names = _task_names(tasks)
    # Validate *every* requested Task before returning personal link metadata.
    for name in names:
        _read("Task", name)
    doc = _connection(False)
    if not doc:
        return []
    return frappe.get_all(LINK, filters={"connection": doc.name, "task": ["in", names]},
        fields=["task", "sync_status", "last_synced", "last_error"])


def _task_names(value):
    value = frappe.parse_json(value) if isinstance(value, str) else value
    if not isinstance(value, list) or not 1 <= len(value) <= 50 or any(
        not isinstance(v, str) or not v or len(v) > 140 for v in value):
        frappe.throw("Choose between 1 and 50 tasks.")
    return list(dict.fromkeys(value))


@frappe.whitelist(methods=["POST"])
def link_tasks(tasks):
    require_access()
    names = _task_names(tasks)
    doc = _lock(_connection().name)
    if not doc.enabled:
        frappe.throw("Connect your Google Calendar first.")
    task_created = {}
    for name in names:
        try:
            task = _read("Task", name)
            event_payload(task, get_url())
            task_created[name] = task.creation
        except ValueError as exc:
            frappe.throw(str(exc))
    existing = set(frappe.get_all(LINK, filters={"connection": doc.name}, pluck="task"))
    if len(existing | set(names)) > 500:
        frappe.throw("A personal calendar can link up to 500 tasks. Remove older links first.")
    for name in names:
        link_name = frappe.db.get_value(LINK, {"connection": doc.name, "task": name}, "name")
        if link_name:
            original_creation = frappe.db.get_value(LINK, link_name, "task_created_on")
            if str(original_creation) != str(task_created[name]):
                frappe.throw("A deleted task name was reused. Remove its old calendar link before adding this task.")
            frappe.db.set_value(LINK, link_name, "sync_status", "Queued")
        else:
            frappe.get_doc({"doctype": LINK, "connection": doc.name, "task": name,
                "task_created_on": task_created[name], "sync_status": "Queued"}).insert(ignore_permissions=True)
    _enqueue(doc.name)
    return {"queued": len(names)}


def _enqueue(name, start_after=None):
    frappe.enqueue("esafe_project_manager.calendar.sync_connection", connection=name,
        start_after=start_after, enqueue_after_commit=True, queue="long", timeout=900,
        job_id="esafe-calendar-" + name + "-" + (start_after or "start"), deduplicate=True)


@frappe.whitelist(methods=["POST"])
def sync_now():
    require_access()
    doc = _connection()
    _enqueue(doc.name)
    return {"queued": True}


@frappe.whitelist()
def linked_tasks(start=0):
    require_access()
    try:
        start = int(start)
        if start < 0:
            raise ValueError
    except (ValueError, TypeError):
        frappe.throw("Choose a valid calendar page.")
    doc = _connection(False)
    if not doc:
        return {"links": [], "has_more": False}
    rows = frappe.get_all(LINK, filters={"connection": doc.name},
        fields=["task", "sync_status", "last_synced", "last_error"],
        order_by="creation desc, name asc", limit_start=start, limit_page_length=51)
    output = []
    for row in rows[:50]:
        try:
            row["subject"] = _read("Task", row.task).subject
        except (frappe.PermissionError, frappe.DoesNotExistError):
            frappe.clear_messages()
            row["subject"] = "Task unavailable"
        output.append(row)
    return {"links": output, "has_more": len(rows) > 50}


def _sync_event(token, link, payload):
    eid = event_id(link.name)
    payload = {**payload, "extendedProperties": {"private": {
        **payload.get("extendedProperties", {}).get("private", {}), "esafe_link": link.name}}}
    headers = {"Authorization": "Bearer " + token}
    url = EVENTS_URL + "/" + eid
    response = _request("GET", url, headers=headers)
    if response.status_code == 410:
        raise CalendarError("This calendar event was deleted in Google. Remove the link and add the task again.")
    if response.status_code == 404:
        response = _request("POST", EVENTS_URL, headers=headers, params={"sendUpdates": "none"},
            json={"id": eid, **payload})
        if response.status_code != 409:
            return _json(response)
        # Another request may have committed the deterministic ID after a timeout.
        response = _request("GET", url, headers=headers)
    existing = _json(response)
    if existing.get("status") == "cancelled":
        raise CalendarError("This calendar event was deleted in Google. Remove the link and add the task again.")
    if existing.get("extendedProperties", {}).get("private", {}).get("esafe_link") != link.name:
        raise CalendarError("The Google event is no longer an ESAFE task. Remove this link before adding again.")
    headers["If-Match"] = existing.get("etag", "")
    # Patch only ESAFE-owned fields; preserve reminders, location, color and attendees.
    return _json(_request("PATCH", url, headers=headers, params={"sendUpdates": "none"}, json=payload))


def sync_connection(connection, start_after=None):
    original_user = frappe.session.user
    try:
        try:
            doc = _lock(connection)
        except frappe.DoesNotExistError:
            return
        if not doc.enabled or not frappe.db.get_value("User", doc.user, "enabled"):
            return
        if not frappe.db.get_single_value("ESAFE Settings", "enable_google_calendar"):
            return
        frappe.set_user(doc.user)
        try:
            require_access()
        except frappe.PermissionError:
            return
        token = None
        filters = {"connection": doc.name}
        if start_after:
            filters["name"] = [">", start_after]
        # Bound remote requests per job; continue after commit for larger calendars.
        rows = frappe.get_all(LINK, filters=filters, fields=["name", "task", "task_created_on", "synced_hash", "sync_status"],
                              order_by="name asc", limit_page_length=11)
        for row in rows[:10]:
            try:
                task = _read("Task", row.task)
                if str(task.creation) != str(row.task_created_on):
                    raise CalendarError("The original task was deleted and its name reused. Remove this calendar link.")
                payload = event_payload(task, get_url())
                digest = payload_hash(payload)
                if digest == row.synced_hash and row.sync_status == "Synced":
                    continue
                token = token or _token(doc)
                _sync_event(token, row, payload)
                values = {"synced_hash": digest, "sync_status": "Synced", "last_error": "", "last_synced": now_datetime()}
            except (frappe.PermissionError, frappe.DoesNotExistError):
                frappe.clear_messages()
                values = {"sync_status": "Paused", "last_error": "Task access is unavailable. Calendar updates are paused."}
            except (ValueError, CalendarError) as exc:
                values = {"sync_status": "Error", "last_error": str(exc)}
            frappe.db.set_value(LINK, row.name, values)
        if len(rows) > 10:
            _enqueue(doc.name, rows[9].name)
        frappe.db.commit()
    finally:
        frappe.set_user(original_user)


def schedule_sync():
    if not frappe.db.get_single_value("ESAFE Settings", "enable_google_calendar"):
        return
    for name in frappe.get_all(CONNECTION, filters={"enabled": 1}, pluck="name"):
        _enqueue(name)


def task_changed(doc, method=None):
    # Enqueued after the Task transaction commits; the worker reads as each user.
    if frappe.flags.in_install or frappe.flags.in_migrate:
        return
    for connection in set(frappe.get_all(LINK, filters={"task": doc.name}, pluck="connection")):
        _enqueue(connection)


@frappe.whitelist(methods=["POST"])
def unlink_task(task):
    require_access()
    # Removing a personal link remains possible after task read permission is revoked.
    doc = _lock(_connection().name)
    name = frappe.db.get_value(LINK, {"connection": doc.name, "task": task}, "name")
    if not name:
        return {"removed": False}
    try:
        response = _request("DELETE", EVENTS_URL + "/" + event_id(name),
            headers={"Authorization": "Bearer " + _token(doc)}, params={"sendUpdates": "none"})
        if response.status_code not in (204, 404, 410):
            raise CalendarError("The calendar event could not be removed. Reconnect or try again.")
    except CalendarError as exc:
        frappe.throw(str(exc))
    frappe.delete_doc(LINK, name, ignore_permissions=True)
    return {"removed": True}


@frappe.whitelist(methods=["POST"])
def disconnect():
    require_access()
    doc = _connection(False)
    if doc:
        doc = _lock(doc.name)
        # Leave existing Google entries alone; remove local links and encrypted token.
        for name in frappe.get_all(LINK, filters={"connection": doc.name}, pluck="name"):
            frappe.delete_doc(LINK, name, ignore_permissions=True)
        frappe.delete_doc(CONNECTION, doc.name, ignore_permissions=True)
    return {"disconnected": True}
