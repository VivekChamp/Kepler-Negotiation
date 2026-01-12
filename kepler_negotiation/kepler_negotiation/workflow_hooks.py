import frappe
from frappe import _
from frappe.utils import flt

def after_workflow_action(doc, action):
    if action != "Request Approval":
        return

    # 1. Strict check: if any non-cancelled approval exists → stop with message
    if frappe.db.exists("Discount Approval", {
        "sales_order": doc.name,
        "docstatus": ["!=", 2]  # not cancelled
    }):
        frappe.msgprint(
            _("A Discount Approval already exists for this Sales Order. Only one is allowed."),
            indicator="red",
            title=_("Duplicate Prevented")
        )
        return

    # 2. Full cleanup of old approvals (draft, submitted, cancelled)
    old_approvals = frappe.get_all("Discount Approval", filters={"sales_order": doc.name})
    for old in old_approvals:
        try:
            old_doc = frappe.get_doc("Discount Approval", old.name)
            if old_doc.docstatus == 1:  # submitted
                old_doc.cancel()
            frappe.delete_doc("Discount Approval", old.name, force=True, ignore_permissions=True)
        except Exception:
            pass  # ignore if already deleted

    # 3. Collect violating items
    violating_items = []
    for item in doc.items:
        min_price = flt(item.get("min_price") or 0)
        max_price = flt(item.get("max_price") or 0)
        rate = flt(item.rate)

        if min_price > 0 and rate < min_price:
            violating_items.append(
                f"Row {item.idx}: {item.item_code} - {item.item_name}\n"
                f"Quoted Price: {rate}\n"
                f"Minimum Price: {min_price}\n"
                f"Maximum Price: {max_price or 'N/A'}\n"
                f"{'-' * 50}"
            )

    if not violating_items:
        frappe.msgprint(_("No items require discount approval."), indicator="green")
        return

    # 4. Create SINGLE Discount Approval
    approval = frappe.new_doc("Discount Approval")
    approval.sales_order = doc.name
    approval.approval_status = "Pending"
    approval.item = "Items requiring Discount Approval:\n\n" + "\n\n".join(violating_items)

    try:
        approval.insert(ignore_permissions=True)
        frappe.db.commit()
        frappe.msgprint(
            title=_("Discount Approval Created"),
            msg=_("Single approval request created for {0} item(s).").format(len(violating_items)),
            indicator="orange"
        )
    except Exception as e:
        frappe.db.rollback()
        frappe.msgprint(
            _("Failed to create Discount Approval: {0}").format(str(e)),
            indicator="red"
        )

        
def validate_sales_order_submit(doc, method):
    violating_items = []

    # 1️⃣ Collect only items below minimum price
    for item in doc.items:
        min_price = flt(item.min_price or 0)
        if min_price and flt(item.rate) < min_price:
            violating_items.append(item.item_code)

    # 2️⃣ If no violations → ALLOW SUBMIT (DO NOTHING)
    if not violating_items:
        return

    # 3️⃣ Check Discount Approval ONLY if violations exist
    approval_status = frappe.db.get_value(
        "Discount Approval",
        {"sales_order": doc.name},
        "approval_status"
    )

    if not approval_status:
        frappe.throw(
            _("Cannot submit Sales Order.<br>"
              "Discount Approval not found for items:<br><b>{0}</b>")
            .format("<br>".join(violating_items))
        )

    if approval_status == "Rejected":
        frappe.throw(_("Cannot submit Sales Order.<br>Discount Approval was Rejected."))

    if approval_status == "Pending":
        frappe.throw(
            _("Cannot submit Sales Order.<br>"
              "Discount Approval is still Pending.<br>"
              "Manager must approve it.")
        )

    # 4️⃣ Approved → just return → ERPNext submits automatically
    return




def discount_approval_on_update(doc, method):
    """
    When Discount Approval status changed to Approved/Rejected,
    update Sales Order workflow_state accordingly.
    Also update rejection reason if rejected.
    """
    if doc.approval_status not in ["Approved", "Rejected"]:
        return

    so_name = doc.sales_order
    if not so_name:
        return

    new_state = doc.approval_status  # "Approved" or "Rejected"

    # Update workflow state
    frappe.db.set_value("Sales Order", so_name, "workflow_state", new_state)

    # If rejected, also update rejection reason
    if new_state == "Rejected" and doc.reason_for_rjection:
        frappe.db.set_value("Sales Order", so_name, "custom_reason_for_rejection", doc.reason_for_rjection)

    frappe.msgprint(
        title="Sales Order Updated",
        msg=f"Sales Order <b>{so_name}</b> state changed to <b>{new_state}</b>",
        indicator="green"
    )


# def discount_approval_on_update(doc, method):
#     if doc.approval_status != "Rejected":
#         return

#     if doc.sales_order and doc.reason_for_rjection:
#         frappe.db.set_value(
#             "Sales Order",
#             doc.sales_order,
#             "custom_reason_for_rejection",
#             doc.reason_for_rjection
#         )



# File: kylepulse/kylepulse/workflow_hooks.py

import frappe

def check_draft_discount_approvals():
    """
    Check for any Discount Approval in Draft state and notify Admin & Sales Manager users via popup.
    Runs every 15 minutes via scheduler.
    """
    # Get all draft Discount Approvals
    drafts = frappe.get_all(
        "Discount Approval",
        filters={"docstatus": 0},  # Draft
        fields=["name"]
    )

    if not drafts:
        return

    # Get all users with Admin or Sales Manager role
    users_to_notify = []
    for u in frappe.get_all("User", filters={"enabled": 1}, fields=["name"]):
        roles = [r.role for r in frappe.get_all("Has Role", filters={"parent": u.name}, fields=["role"])]
        if "Administrator" in roles or "Sales Manager" in roles:
            users_to_notify.append(u.name)

    if not users_to_notify:
        return

    # Send popup notification to each user
    for d in drafts:
        for user in users_to_notify:
            frappe.publish_realtime(
                event="msgprint",
                message=f"⚠️ Discount Approval {d.name} is still in Draft",
                user=user
            )


