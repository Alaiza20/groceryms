# ================================================================
# routes/customers.py — Customer management routes
# Two types: walk_in (anonymous) and regular (named)
# Regular customers can take Udhar — walk_in cannot
# ================================================================

from flask import Blueprint, jsonify, request
from config import supabase
import re

customers_bp = Blueprint("customers", __name__)

def validate_phone(phone):
    return bool(re.match(r'^\d{4}-\d{7}$', phone))


@customers_bp.route("/", methods=["GET"])
def get_all():
    result = supabase.table("customers")\
        .select("*").order("name").execute()
    return jsonify(result.data)


@customers_bp.route("/search", methods=["GET"])
def search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify([])
    result = supabase.table("customers")\
        .select("customer_id,name,phone,customer_type")\
        .ilike("name", f"%{q}%").limit(10).execute()
    return jsonify(result.data)


@customers_bp.route("/<int:customer_id>", methods=["GET"])
def get_one(customer_id):
    result = supabase.table("customers")\
        .select("*").eq("customer_id", customer_id).single().execute()
    return jsonify(result.data)


@customers_bp.route("/", methods=["POST"])
def create():
    data = request.get_json()
    customer_type = data.get("customer_type", "walk_in").strip()
    name    = data.get("name", "").strip() if data.get("name") else None
    phone   = data.get("phone", "").strip() if data.get("phone") else None
    city    = data.get("city", "").strip() if data.get("city") else None
    address = data.get("address", "").strip() if data.get("address") else None

    if customer_type not in ["walk_in", "regular"]:
        return jsonify({"error": "customer_type must be walk_in or regular"}), 400
    if customer_type == "regular":
        if not name:
            return jsonify({"error": "name is required for regular customers"}), 400
        if not phone:
            return jsonify({"error": "phone is required for regular customers"}), 400
    if phone and not validate_phone(phone):
        return jsonify({"error": "phone must be in format 03XX-XXXXXXX"}), 400

    try:
        result = supabase.table("customers").insert({
            "customer_type": customer_type,
            "name": name, "phone": phone,
            "city": city, "address": address
        }).execute()
        return jsonify(result.data[0]), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@customers_bp.route("/<int:customer_id>", methods=["PUT"])
def update(customer_id):
    data = request.get_json()
    update_data = {}
    if "name" in data:
        update_data["name"] = data["name"].strip() if data["name"] else None
    if "phone" in data:
        phone = data["phone"].strip() if data["phone"] else None
        if phone and not validate_phone(phone):
            return jsonify({"error": "phone must be in format 03XX-XXXXXXX"}), 400
        update_data["phone"] = phone
    if "city" in data:
        update_data["city"] = data["city"].strip() if data["city"] else None
    if "address" in data:
        update_data["address"] = data["address"].strip() if data["address"] else None
    try:
        result = supabase.table("customers")\
            .update(update_data).eq("customer_id", customer_id).execute()
        return jsonify(result.data[0])
    except Exception as e:
        return jsonify({"error": str(e)}), 400


@customers_bp.route("/<int:customer_id>", methods=["DELETE"])
def delete(customer_id):
    try:
        supabase.table("customers")\
            .delete().eq("customer_id", customer_id).execute()
        return jsonify({"message": "Customer deleted successfully"})
    except Exception as e:
        return jsonify({"error": str(e)}), 400