import frappe
from esafe_project_manager import __version__

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/esafe"
        raise frappe.Redirect
    from esafe_project_manager.api import require_access
    require_access()
    context.csrf_token = frappe.sessions.get_csrf_token()
    context.asset_version = __version__
    context.no_cache = 1
