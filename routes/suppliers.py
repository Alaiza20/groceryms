# ================================================================
# routes/suppliers.py — Supplier management routes
# Suppliers matched to low stock products via category
# Category endpoint used by AI to find relevant suppliers
# ================================================================

from flask import Blueprint, jsonify, request
from config import supabase
import re

suppliers_bp = Blueprint("suppliers", __name__)

# Allowed categories — must match products table exactly
ALLOWED_CATEGORIES = [
    "grains", "beverages", "dairy",
    "cleaning", "snacks", "frozen",
    "kitchen", "other"
]


# Layer 2: validate Pakistani phone format 0XXX-XXXXXXX
def validate_phone(phone):
    return bool(re.match(r'^\d{4}-\d{7}$', phone))


# Layer 2: validate email format
def validate_email(email):
    return bool(re.match(
        r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$', email
    ))


# GET /api/suppliers/ — all suppliers ordered by name
@suppliers_bp.route("/", methods=["GET"])
def get_all():
    result = supabase.table("suppliers")\
        .select("*").order("name").execute()
    return jsonify(result.data)


# GET /api/suppliers/search?q= — autocomplete search on supplier name
@suppliers_bp.route("/search", methods=["GET"])
def search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify([])
    result = supabase.table("suppliers")\
        .select("*")\
        .ilike("name", f"%{q}%")\
        .limit(10).execute()
    return jsonify(result.data)


# GET /api/suppliers/category/<cat> — suppliers for a specific category
# Used by AI: when Rice is low it finds all grains suppliers
@suppliers_bp.route("/category/<string:category>", methods=["GET"])
def get_by_category(category):
    result = supabase.table("suppliers")\
        .select("*")\
        .eq("category", category).execute()
    return jsonify(result.data)


# POST /api/suppliers/ — create new supplier
# Validates phone format, email format, and category
@suppliers_bp.route("/", methods=["POST"])
def create():
    data = request.get_json()

    # Clean and extract all fields
    name     = data.get("name", "").strip()
    phone    = data.get("phone", "").strip()
    category = data.get("category", "").strip().lower()
    email    = data.get("email", "").strip().lower() if data.get("email") else None
    address  = data.get("address", "").strip() if data.get("address") else None
    notes    = data.get("notes", "").strip() if data.get("notes") else None

    # Layer 2: required field checks
    if not name:
        return jsonify({"error": "name is required"}), 400
    if not phone:
        return jsonify({"error": "phone is required"}), 400
    if not validate_phone(phone):
        return jsonify({"error": "phone must be in format 0XXX-XXXXXXX"}), 400
    if not category or category not in ALLOWED_CATEGORIES:
        return jsonify({"error": f"category must be one of {ALLOWED_CATEGORIES}"}), 400
    if email and not validate_email(email):
        return jsonify({"error": "Invalid email format"}), 400

    try:
        result = supabase.table("suppliers").insert({
            "name":     name,
            "phone":    phone,
            "category": category,
            "email":    email,
            "address":  address,
            "notes":    notes
        }).execute()
        return jsonify(result.data[0]), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# PUT /api/suppliers/<id> — update supplier fields
# Only updates fields that are included in the request
@suppliers_bp.route("/<int:supplier_id>", methods=["PUT"])
def update(supplier_id):
    data = request.get_json()
    update_data = {}

    if "name" in data:
        name = data["name"].strip()
        if not name:
            return jsonify({"error": "name cannot be empty"}), 400
        update_data["name"] = name

    if "phone" in data:
        phone = data["phone"].strip()
        if not validate_phone(phone):
            return jsonify({"error": "phone must be in format 0XXX-XXXXXXX"}), 400
        update_data["phone"] = phone

    if "category" in data:
        cat = data["category"].strip().lower()
        if cat not in ALLOWED_CATEGORIES:
            return jsonify({"error": f"category must be one of {ALLOWED_CATEGORIES}"}), 400
        update_data["category"] = cat

    if "email" in data:
        email = data["email"].strip().lower() if data["email"] else None
        if email and not validate_email(email):
            return jsonify({"error": "Invalid email format"}), 400
        update_data["email"] = email

    if "address" in data:
        update_data["address"] = data["address"].strip() if data["address"] else None

    if "notes" in data:
        update_data["notes"] = data["notes"].strip() if data["notes"] else None

    try:
        result = supabase.table("suppliers")\
            .update(update_data).eq("supplier_id", supplier_id).execute()
        return jsonify(result.data[0])
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# DELETE /api/suppliers/<id> — delete supplier
# Database blocks if supplier has purchase order history
@suppliers_bp.route("/<int:supplier_id>", methods=["DELETE"])
def delete(supplier_id):
    try:
        supabase.table("suppliers")\
            .delete().eq("supplier_id", supplier_id).execute()
        return jsonify({"message": "Supplier deleted successfully"})
    except Exception as e:
        return jsonify({"error": str(e)}), 400