import frappe


def plan_query(user=None):
    user = user or frappe.session.user
    return "`tabESAFE AI Plan`.`owner` = " + frappe.db.escape(user)


def plan_permission(doc, user=None, permission_type=None):
    return doc.owner == (user or frappe.session.user)
