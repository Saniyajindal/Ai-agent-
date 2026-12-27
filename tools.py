from datetime import datetime
from database import ORDERS_DB, log_agent_action, generate_next_order_id

def normalize_order_id(order_id: str) -> str:
    clean = order_id.strip().upper().lstrip("#")
    if clean.isdigit():
        return f"ORD-{clean}"
    for prefix in ("ORDER ", "ORDER-", "ORD "):
        if clean.startswith(prefix):
            suffix = clean[len(prefix):].strip()
            if suffix.isdigit():
                return f"ORD-{suffix}"
    return clean

def get_order_details(order_id: str) -> dict:
    """Fetch order details by order ID."""
    clean_id = normalize_order_id(order_id)
    order = ORDERS_DB.get(clean_id)
    if not order:
        result = {"error": f"Order {order_id} not found."}
        log_agent_action("get_order_details", clean_id, "BLOCKED", result["error"])
        return result

    log_agent_action("get_order_details", clean_id, "INFO", f"Fetched status: {order['status']}")
    return order

def check_return_eligibility(order_id: str) -> dict:
    """Check if an order is eligible for return or replacement based on policy."""
    clean_id = normalize_order_id(order_id)
    order = ORDERS_DB.get(clean_id)
    if not order:
        result = {"eligible": False, "reason": "Order not found."}
        log_agent_action("check_return_eligibility", clean_id, "BLOCKED", result["reason"])
        return result

    if not order.get("is_returnable", True):
        result = {"eligible": False, "reason": "This item is non-returnable per store policy."}
        log_agent_action("check_return_eligibility", clean_id, "BLOCKED", result["reason"])
        return result

    if order["return_status"] in ["RETURN_REQUESTED", "REPLACEMENT_REQUESTED"]:
        result = {
            "eligible": False,
            "reason": f"Action blocked: order {clean_id} already has status '{order['return_status']}'."
        }
        log_agent_action("check_return_eligibility", clean_id, "BLOCKED", result["reason"])
        return result

    if order["status"] != "DELIVERED":
        result = {
            "eligible": False,
            "reason": f"Order is currently '{order['status']}'. Returns/replacements are only permitted for delivered items."
        }
        log_agent_action("check_return_eligibility", clean_id, "BLOCKED", result["reason"])
        return result

    if not order.get("delivery_date"):
        result = {"eligible": False, "reason": "Delivery date record is missing; please escalate to support."}
        log_agent_action("check_return_eligibility", clean_id, "BLOCKED", result["reason"])
        return result

    delivery_date = datetime.strptime(order["delivery_date"], "%Y-%m-%d")
    days_since_delivery = (datetime.now() - delivery_date).days

    if days_since_delivery > order["return_window_days"]:
        result = {
            "eligible": False,
            "reason": f"Delivery was {days_since_delivery} days ago, exceeding the {order['return_window_days']}-day return window."
        }
        log_agent_action("check_return_eligibility", clean_id, "BLOCKED", result["reason"])
        return result

    result = {
        "eligible": True,
        "reason": f"Delivered {days_since_delivery} days ago. Within valid {order['return_window_days']}-day window."
    }
    log_agent_action("check_return_eligibility", clean_id, "ALLOWED", result["reason"])
    return result

def initiate_return(order_id: str, return_reason: str) -> dict:
    """Initiates a return for a verified eligible order."""
    clean_id = normalize_order_id(order_id)
    eligibility = check_return_eligibility(clean_id)
    if not eligibility["eligible"]:
        result = {"success": False, "message": eligibility["reason"]}
        log_agent_action("initiate_return", clean_id, "BLOCKED", result["message"])
        return result

    order = ORDERS_DB[clean_id]
    order["return_status"] = "RETURN_REQUESTED"
    order["return_reason"] = return_reason.strip()
    result = {
        "success": True,
        "message": f"Return successfully initiated for order {clean_id}. Return pickup scheduled within 48 hours."
    }
    log_agent_action("initiate_return", clean_id, "ALLOWED", f"Reason: {order['return_reason']}")
    return result

def create_replacement(order_id: str, reason: str) -> dict:
    """Creates a brand-new replacement order in the database for a verified eligible delivered order."""
    clean_id = normalize_order_id(order_id)
    eligibility = check_return_eligibility(clean_id)
    if not eligibility["eligible"]:
        result = {"success": False, "message": eligibility["reason"]}
        log_agent_action("create_replacement", clean_id, "BLOCKED", result["message"])
        return result

    orig = ORDERS_DB[clean_id]
    orig["return_status"] = "REPLACEMENT_REQUESTED"
    orig["return_reason"] = reason.strip()

    new_id = generate_next_order_id()
    ORDERS_DB[new_id] = {
        "order_id": new_id,
        "customer_id": orig["customer_id"],
        "item_name": f"{orig['item_name']} (Replacement)",
        "status": "PROCESSING",
        "delivery_date": None,
        "return_window_days": orig["return_window_days"],
        "is_returnable": True,
        "return_status": "NONE",
        "shipping_address": orig["shipping_address"]
    }

    result = {
        "success": True,
        "replacement_order_id": new_id,
        "message": f"Replacement approved for {clean_id}. New order {new_id} created in PROCESSING state."
    }
    log_agent_action("create_replacement", clean_id, "ALLOWED", f"Created new order {new_id} — Reason: {reason.strip()}")
    return result

def cancel_order(order_id: str, cancellation_reason: str) -> dict:
    """Cancels an order if it has not yet been shipped, delivered, or already cancelled."""
    clean_id = normalize_order_id(order_id)
    order = ORDERS_DB.get(clean_id)
    if not order:
        result = {"success": False, "message": f"Order {order_id} not found."}
        log_agent_action("cancel_order", clean_id, "BLOCKED", result["message"])
        return result

    if order["status"] == "CANCELLED":
        result = {"success": False, "message": f"Order {clean_id} is already cancelled."}
        log_agent_action("cancel_order", clean_id, "BLOCKED", result["message"])
        return result

    if order["status"] in ["SHIPPED", "DELIVERED"]:
        result = {
            "success": False,
            "message": f"Cannot cancel order {clean_id}. Current status is '{order['status']}'. Once shipped, items can only be returned after delivery."
        }
        log_agent_action("cancel_order", clean_id, "BLOCKED", result["message"])
        return result

    order["status"] = "CANCELLED"
    order["cancellation_reason"] = cancellation_reason.strip()
    result = {
        "success": True,
        "message": f"Order {clean_id} has been successfully cancelled. Refund initiated to original payment method."
    }
    log_agent_action("cancel_order", clean_id, "ALLOWED", f"Cancelled ({order['cancellation_reason']})")
    return result

def update_shipping_address(order_id: str, new_address: str) -> dict:
    """Updates the delivery address if the order has not been dispatched yet."""
    clean_id = normalize_order_id(order_id)
    order = ORDERS_DB.get(clean_id)
    if not order:
        result = {"success": False, "message": f"Order {order_id} not found."}
        log_agent_action("update_shipping_address", clean_id, "BLOCKED", result["message"])
        return result

    if not new_address.strip():
        result = {"success": False, "message": "New shipping address cannot be empty."}
        log_agent_action("update_shipping_address", clean_id, "BLOCKED", result["message"])
        return result

    if order["status"] in ["SHIPPED", "DELIVERED", "CANCELLED"]:
        result = {
            "success": False,
            "message": f"Cannot update address for order {clean_id} because status is '{order['status']}'."
        }
        log_agent_action("update_shipping_address", clean_id, "BLOCKED", result["message"])
        return result

    old_address = order["shipping_address"]
    order["shipping_address"] = new_address.strip()
    result = {
        "success": True,
        "message": f"Shipping address for order {clean_id} updated from '{old_address}' to '{order['shipping_address']}'."
    }
    log_agent_action("update_shipping_address", clean_id, "ALLOWED", f"Updated to: {order['shipping_address']}")
    return result

def escalate_to_human(order_id: str, reason: str) -> dict:
    """Escalates complex issues or exceptions to human support staff."""
    clean_id = normalize_order_id(order_id)
    ticket_id = f"TICK-{datetime.now().strftime('%H%M%S')}"
    result = {
        "escalated": True,
        "ticket_id": ticket_id,
        "summary": f"Escalated order {clean_id}: {reason}"
    }
    log_agent_action("escalate_to_human", clean_id, "ESCALATED", f"{ticket_id} — {reason}")
    return result

AVAILABLE_TOOLS = {
    "get_order_details": get_order_details,
    "check_return_eligibility": check_return_eligibility,
    "initiate_return": initiate_return,
    "create_replacement": create_replacement,
    "cancel_order": cancel_order,
    "update_shipping_address": update_shipping_address,
    "escalate_to_human": escalate_to_human
}
