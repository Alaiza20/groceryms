# ================================================================
# routes/uom.py — Unit of Measure routes
# Manages the UOM master lookup table
# ================================================================

from flask import Blueprint, jsonify, request
from config import supabase

uom_bp = Blueprint("uom", __name__)


# GET /api/uom/ — return all units ordered by name
@uom_bp.route("/", methods=["GET"])
def get_all():
    result = supabase.table("uom")        .select("*")        .order("uom_name")        .execute()
    return jsonify(result.data)


# GET /api/uom/search?q= — autocomplete as user types
# Returns matching units starting with the query string
@uom_bp.route("/search", methods=["GET"])
def search():
    # Get search query, trim spaces, convert to lowercase
    q = request.args.get("q", "").strip().lower()
    if not q:
        return jsonify([])

    # ILIKE = case insensitive search, % = any chars after
    result = supabase.table("uom")        .select("*")        .ilike("uom_name", f"{q}%")        .limit(10)        .execute()
    return jsonify(result.data)


# POST /api/uom/ — add a new unit
# Layer 2: trims spaces and converts to lowercase before saving
@uom_bp.route("/", methods=["POST"])
def create():
    data = request.get_json()

    # Clean input — Layer 2 validation
    uom_name   = data.get("uom_name", "").strip().lower()
    uom_symbol = data.get("uom_symbol", "").strip().lower()

    # Both fields are required
    if not uom_name:
        return jsonify({"error": "uom_name is required"}), 400
    if not uom_symbol:
        return jsonify({"error": "uom_symbol is required"}), 400

    # Save to database — Layer 3 UNIQUE constraint handles duplicates
    try:
        result = supabase.table("uom").insert({
            "uom_name":   uom_name,
            "uom_symbol": uom_symbol
        }).execute()
        return jsonify(result.data[0]), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400

# PUT /api/uom/<id> — update a unit
@uom_bp.route("/<int:uom_id>", methods=["PUT"])
def update(uom_id):
    data = request.get_json()

    uom_name   = data.get("uom_name", "").strip().lower()
    uom_symbol = data.get("uom_symbol", "").strip().upper()

    if not uom_name:
        return jsonify({"error": "uom_name is required"}), 400
    if not uom_symbol:
        return jsonify({"error": "uom_symbol is required"}), 400

    try:
        result = supabase.table("uom").update({
            "uom_name":   uom_name,
            "uom_symbol": uom_symbol
        }).eq("uom_id", uom_id).execute()
        return jsonify(result.data[0])
    except Exception as e:
        return jsonify({"error": str(e)}), 400
# DELETE /api/uom/<id> — remove a unit
# DB will block if any product uses this unit (ON DELETE RESTRICT)
@uom_bp.route("/<int:uom_id>", methods=["DELETE"])
def delete(uom_id):
    try:
        supabase.table("uom")            .delete()            .eq("uom_id", uom_id)            .execute()
        return jsonify({"message": "UOM deleted successfully"})
    except Exception as e:
        return jsonify({"error": str(e)}), 400