# ================================================================
# routes/payments.py — Payment recording routes
# Multiple payments allowed per order
# Balance derived: order.total_amount - SUM(payments)
# Updates customer_udhar amount when partial payment made
# ================================================================

from flask import Blueprint, jsonify, request
from config import supabase
from datetime import datetime, timezone

payments_bp = Blueprint("payments", __name__)

ALLOWED_METHODS = ["cash", "easypaisa", "jazzcash", "bank_transfer", "card"]


# GET /api/payments/ — all payments with order and customer joined
@payments_bp.route("/", methods=["GET"])
def get_all():
    result = supabase.table("payments") \
        .select("*, orders(total_amount,order_status,customers(name))") \
        .order("payment_date", desc=True).execute()
    return jsonify(result.data)


# GET /api/payments/order/<id> — all payments for a specific order
@payments_bp.route("/order/<int:order_id>", methods=["GET"])
def get_by_order(order_id):
    result = supabase.table("payments") \
        .select("*").eq("order_id", order_id) \
        .order("payment_date", desc=True).execute()
    return jsonify(result.data)


# POST /api/payments/ — record a payment against an order
@payments_bp.route("/", methods=["POST"])
def create():
    data = request.get_json()

    # Validate required fields
    for field in ["order_id", "amount_paid", "payment_method"]:
        if data.get(field) is None:
            return jsonify({"error": f"{field} is required"}), 400

    if data["payment_method"] not in ALLOWED_METHODS:
        return jsonify({"error": f"payment_method must be one of {ALLOWED_METHODS}"}), 400

    amount_paid = float(data["amount_paid"])
    if amount_paid <= 0:
        return jsonify({"error": "amount_paid must be greater than zero"}), 400

    # Fetch order to verify it exists and get total amount
    order = supabase.table("orders") \
        .select("total_amount,order_status,customer_id") \
        .eq("order_id", data["order_id"]).single().execute()
    if not order.data:
        return jsonify({"error": "Order not found"}), 404
    if order.data["order_status"] in ["cancelled", "refunded"]:
        return jsonify({"error": "Cannot pay a cancelled or refunded order"}), 400

    total_amount = float(order.data["total_amount"])

    # Calculate how much has already been paid for this order
    existing = supabase.table("payments") \
        .select("amount_paid").eq("order_id", data["order_id"]).execute()
    total_paid_so_far = sum(float(p["amount_paid"]) for p in existing.data)

    # Round to 2 decimal places to avoid floating point precision errors
    # e.g. 360000.00 - 360000.00 should be 0.00 not -0.000001
    remaining_before = round(total_amount - total_paid_so_far, 2)
    amount_paid      = round(amount_paid, 2)

    # Block payment if order is already fully paid
    if remaining_before <= 0:
        return jsonify({"error": "This order is already fully paid"}), 400

    # Payment cannot exceed remaining balance
    if amount_paid > remaining_before:
        return jsonify({
            "error": f"Amount exceeds remaining balance of PKR {remaining_before:.2f}"
        }), 400

    # Cap to remaining to handle any tiny rounding edge cases
    amount_paid = min(amount_paid, remaining_before)

    try:
        # Save the payment record
        result = supabase.table("payments").insert({
            "order_id":       data["order_id"],
            "amount_paid":    amount_paid,
            "payment_method": data["payment_method"],
            "notes":          data.get("notes")
        }).execute()

        # Calculate new remaining balance after this payment
        total_paid_now = round(total_paid_so_far + amount_paid, 2)
        remaining_now  = round(total_amount - total_paid_now, 2)

        # Update order status based on remaining balance
        # remaining_now <= 0 means fully paid
        new_status = "paid" if remaining_now <= 0 else "partial"
        supabase.table("orders").update({
            "order_status": new_status
        }).eq("order_id", data["order_id"]).execute()

        # ── UDHAR UPDATE LOGIC ────────────────────────────────────
        # Always fetch fresh udhar records for this order
        existing_udhar = supabase.table("customer_udhar") \
            .select("udhar_id, amount, status") \
            .eq("order_id", data["order_id"]).execute()

        if remaining_now > 0:
            # Still has unpaid balance — update udhar amount to new remaining
            if existing_udhar.data:
                # Update existing udhar with new remaining amount and partial status
                supabase.table("customer_udhar").update({
                    "status": "partial",
                    "amount": remaining_now
                }).eq("order_id", data["order_id"]).execute()
            else:
                # No udhar record yet — create one
                supabase.table("customer_udhar").insert({
                    "customer_id": order.data["customer_id"],
                    "order_id":    data["order_id"],
                    "amount":      remaining_now,
                    "status":      "partial"
                }).execute()

        else:
            # Order fully paid — mark udhar as paid
            # Use amount = 0.01 because database constraint requires amount > 0
            # Status = paid means this record is settled — amount value irrelevant
            if existing_udhar.data:
                supabase.table("customer_udhar").update({
                    "status":  "paid",
                    "amount":  0.01,
                    "paid_at": datetime.now(timezone.utc).isoformat()
                }).eq("order_id", data["order_id"]).execute()

        return jsonify({
            "payment":      result.data[0],
            "order_status": new_status,
            "total_paid":   total_paid_now,
            "remaining":    remaining_now
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 400