app_name = "esafe_project_manager"
app_title = "ESAFE Project Manager"
app_publisher = "ESAFE"
app_description = "Project execution and AI-assisted planning for ERPNext"
app_email = ""
# Original implementation; third-party application code has not been incorporated.
required_apps = ["erpnext"]
after_install = "esafe_project_manager.install.setup"
after_migrate = "esafe_project_manager.install.setup"
add_to_apps_screen = [{
    "name": app_name,
    "logo": "/assets/esafe_project_manager/logo.svg",
    "title": app_title,
    "route": "/esafe",
    "has_permission": "esafe_project_manager.api.can_access",
}]
website_route_rules = [{"from_route": "/esafe/<path:app_path>", "to_route": "esafe"}]
scheduler_events = {"cron": {
    "*/15 * * * *": ["esafe_project_manager.calendar.schedule_sync"],
    "* * * * *": ["esafe_project_manager.social.schedule_due"],
}}
ignore_links_on_delete = ["ESAFE Calendar Task"]
permission_query_conditions = {
    "ESAFE AI Plan": "esafe_project_manager.permissions.plan_query",
}
has_permission = {"ESAFE AI Plan": "esafe_project_manager.permissions.plan_permission"}
doctype_js = {
    "CRM Deal": "public/js/crm_deal.js",
    "HD Ticket": "public/js/hd_ticket.js",
}

for _kind, _doctype in {
    "resource": "ESAFE Resource", "allocation": "ESAFE Allocation",
    "appointment": "ESAFE Appointment", "checklist": "ESAFE Checklist",
    "template": "ESAFE Checklist Template", "board": "ESAFE Board", "post": "ESAFE Social Post",
}.items():
    permission_query_conditions[_doctype] = f"esafe_project_manager.operations.{_kind}_query"
    has_permission[_doctype] = "esafe_project_manager.operations.record_permission"
has_permission["File"] = "esafe_project_manager.operations.protected_file_permission"
permission_query_conditions["File"] = "esafe_project_manager.operations.protected_file_query"
doc_events = {
    "File": {"validate": "esafe_project_manager.operations.validate_file", "on_trash": "esafe_project_manager.operations.protect_file_delete"},
    "Project": {"validate": "esafe_project_manager.operations.validate_drive_field"},
    "Task": {"validate": "esafe_project_manager.operations.validate_drive_field",
             "on_update": "esafe_project_manager.calendar.task_changed"},
}
