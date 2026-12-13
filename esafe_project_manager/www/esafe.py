import frappe

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/esafe"
        raise frappe.Redirect
    from esafe_project_manager.api import require_access
    require_access()
    context.csrf_token = frappe.sessions.get_csrf_token()
    context.no_cache = 1
