# ================================================================
# routes/customer_udhar.py — Customer credit tracking routes
# Tracks credit events not balances
# Balance is always derived: order.total - SUM(payments)
# Used for WhatsApp reminders and risky customer detection
# ================================================================

from flask import Blueprint, jsonify, request
from config import supabase
from datetime import datetime, timezone

customer_udhar_bp = Blueprint("customer_udhar", __name__)


# GET /api/customer_udhar/ — all customer udhar with details joined
@customer_udhar_bp.route("/", methods=["GET"])
def get_all():
    result = supabase.table("customer_udhar")\
        .select("*, customers(name,phone), orders(total_amount,created_at)")\
        .order("created_at", desc=True).execute()
    return jsonify(result.data)


# POST /api/customer_udhar/ — create a new udhar record
# Called when order is marked as pending or partial payment is made
@customer_udhar_bp.route("/", methods=["POST"])
def create():
    data = request.get_json()

    # Validate required fields
    required = ["customer_id", "order_id", "amount"]
    for field in required:
        if field not in data or data[field] is None:
            return jsonify({"error": f"{field} is required"}), 400

    if float(data["amount"]) <= 0:
        return jsonify({"error": "amount must be greater than 0"}), 400

    payload = {
        "customer_id": int(data["customer_id"]),
        "order_id":    int(data["order_id"]),
        "amount":      float(data["amount"]),
        "status":      data.get("status", "pending"),
        "notes":       data.get("notes", None),
        "due_date":    data.get("due_date", None),
    }

    try:
        result = supabase.table("customer_udhar").insert(payload).execute()
        return jsonify(result.data[0]), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# GET /api/customer_udhar/customer/<id> — all udhar for one customer
@customer_udhar_bp.route("/customer/<int:customer_id>", methods=["GET"])
def get_by_customer(customer_id):
    result = supabase.table("customer_udhar")\
        .select("*, orders(total_amount,created_at)")\
        .eq("customer_id", customer_id)\
        .order("created_at", desc=True).execute()
    return jsonify(result.data)


# GET /api/customer_udhar/pending — pending udhar for AI reminders
@customer_udhar_bp.route("/pending", methods=["GET"])
def get_pending():
    result = supabase.table("customer_udhar")\
        .select("*, customers(name,phone), orders(total_amount)")\
        .in_("status", ["pending", "partial"])\
        .order("created_at").execute()
    return jsonify(result.data)


# PUT /api/customer_udhar/<id> — update status, due date, reminder fields
@customer_udhar_bp.route("/<int:udhar_id>", methods=["PUT"])
def update(udhar_id):
    data = request.get_json()
    update_data = {}

    if "status" in data:
        if data["status"] not in ["pending", "partial", "paid"]:
            return jsonify({"error": "status must be pending, partial, or paid"}), 400
        update_data["status"] = data["status"]
        if data["status"] == "paid":
            update_data["paid_at"] = datetime.now(timezone.utc).isoformat()

    if "amount" in data:
        update_data["amount"] = float(data["amount"])

    if "due_date" in data:
        update_data["due_date"] = data["due_date"]

    if "notes" in data:
        update_data["notes"] = data["notes"]

    if "reminder_sent" in data:
        update_data["reminder_sent"]    = data["reminder_sent"]
        update_data["last_reminder_at"] = datetime.now(timezone.utc).isoformat()

    try:
        result = supabase.table("customer_udhar")\
            .update(update_data).eq("udhar_id", udhar_id).execute()
        return jsonify(result.data[0])
    except Exception as e:
        return jsonify({"error": str(e)}), 400