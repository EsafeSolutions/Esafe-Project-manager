"""Pure integration policy; source application status labels are never hardcoded."""
import hashlib

from esafe_project_manager.planning import text

SOURCE_TYPES = {"deal": "CRM Deal", "ticket": "HD Ticket"}


def source_type(kind):
    if kind not in SOURCE_TYPES:
        raise ValueError("Choose a CRM deal or Helpdesk ticket.")
    return SOURCE_TYPES[kind]


def handover_key(kind, name):
    doctype = source_type(kind)
    name = text(name, "Source record", 140, True)
    return hashlib.sha256(f"{doctype}\0{name}".encode()).hexdigest()


def eligibility(kind, status_type, is_merged=False):
    source_type(kind)
    if kind == "deal" and status_type != "Won":
        return "Only a deal in a status classified as Won can become a project."
    if kind == "ticket":
        if is_merged:
            return "Merged tickets cannot be escalated. Open the surviving ticket in Helpdesk."
        if status_type not in ("Open", "Paused"):
            return "Reopen this ticket in Helpdesk before creating delivery work."
    return None


def confirm_customer(mapped, chosen, *, customer_required=False):
    if customer_required and not chosen:
        raise ValueError("Select an existing ERPNext customer before converting this source.")
    if mapped and mapped != chosen:
        raise ValueError("The selected customer does not match the source's ERPNext customer mapping.")


def require_approval(approved):
    if approved is not True and approved != 1:
        raise ValueError("Review the target scope and confirm the handover before creating records.")
