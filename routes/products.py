# ================================================================
# routes/products.py — Product catalogue routes
# Auto creates inventory record when new product is added
# Pack consistency enforced: both pack_size and pack_uom_id
# must exist together or both must be empty
# ================================================================

from flask import Blueprint, jsonify, request
from config import supabase

products_bp = Blueprint("products", __name__)

ALLOWED_CATEGORIES = [
    "grains", "beverages", "dairy",
    "cleaning", "snacks", "frozen",
    "kitchen", "other"
]


# GET /api/products/ — all products with UOM names joined
@products_bp.route("/", methods=["GET"])
def get_all():
    result = supabase.table("products")\
        .select("*, base_uom:uom!fk_products_base_uom(uom_name,uom_symbol), pack_uom:uom!fk_products_pack_uom(uom_name,uom_symbol)")\
        .order("product_name").execute()
    return jsonify(result.data)


# GET /api/products/search?q= — autocomplete search on product name
# Returns matching products as user types in search field
@products_bp.route("/search", methods=["GET"])
def search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify([])
    result = supabase.table("products")\
        .select("product_id,product_name,price_per_base_unit,price_per_pack,pack_size,category")\
        .ilike("product_name", f"%{q}%").limit(10).execute()
    return jsonify(result.data)


# GET /api/products/<id> — single product with full details
@products_bp.route("/<int:product_id>", methods=["GET"])
def get_one(product_id):
    result = supabase.table("products")\
        .select("*").eq("product_id", product_id).single().execute()
    return jsonify(result.data)


# POST /api/products/ — create new product
# Also auto creates an inventory record with zero stock
@products_bp.route("/", methods=["POST"])
def create():
    data = request.get_json()

    # Extract and clean all fields
    product_name        = data.get("product_name", "").strip()
    base_uom_id         = data.get("base_uom_id")
    pack_uom_id         = data.get("pack_uom_id")
    pack_size           = data.get("pack_size")
    price_per_base_unit = data.get("price_per_base_unit")
    price_per_pack      = data.get("price_per_pack")
    category            = data.get("category", "").strip().lower()
    description         = data.get("description", "").strip() if data.get("description") else None

    # Layer 2: required field validation
    if not product_name:
        return jsonify({"error": "product_name is required"}), 400
    if not base_uom_id:
        return jsonify({"error": "base_uom_id is required"}), 400
    if price_per_base_unit is None:
        return jsonify({"error": "price_per_base_unit is required"}), 400
    if float(price_per_base_unit) < 0:
        return jsonify({"error": "price cannot be negative"}), 400
    if category not in ALLOWED_CATEGORIES:
        return jsonify({"error": f"category must be one of {ALLOWED_CATEGORIES}"}), 400

    # Layer 2: pack_size and pack_uom_id must both exist or both be empty
    if (pack_size is None) != (pack_uom_id is None):
        return jsonify({"error": "pack_size and pack_uom_id must both be provided or both be empty"}), 400
    if pack_size and float(pack_size) <= 0:
        return jsonify({"error": "pack_size must be greater than zero"}), 400

    try:
        # Step 1: Insert the product record
        product_result = supabase.table("products").insert({
            "product_name":        product_name,
            "base_uom_id":         base_uom_id,
            "pack_uom_id":         pack_uom_id,
            "pack_size":           pack_size,
            "price_per_base_unit": float(price_per_base_unit),
            "price_per_pack":      float(price_per_pack) if price_per_pack else None,
            "category":            category,
            "description":         description
        }).execute()

        product_id = product_result.data[0]["product_id"]

        # Step 2: Auto create inventory record with zero stock
        # Owner sets minimum level and reorder quantity later
        supabase.table("inventory").insert({
            "product_id":          product_id,
            "quantity_available":  0,
            "minimum_stock_level": 0,
            "reorder_quantity":    0
        }).execute()

        return jsonify(product_result.data[0]), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# PUT /api/products/<id> — update product fields
# Only updates fields that are sent in the request
@products_bp.route("/<int:product_id>", methods=["PUT"])
def update(product_id):
    data = request.get_json()
    update_data = {}

    if "product_name" in data:
        name = data["product_name"].strip()
        if not name:
            return jsonify({"error": "product_name cannot be empty"}), 400
        update_data["product_name"] = name

    if "price_per_base_unit" in data:
        price = float(data["price_per_base_unit"])
        if price < 0:
            return jsonify({"error": "price cannot be negative"}), 400
        update_data["price_per_base_unit"] = price

    if "price_per_pack" in data:
        update_data["price_per_pack"] = float(data["price_per_pack"]) if data["price_per_pack"] else None

    if "category" in data:
        cat = data["category"].strip().lower()
        if cat not in ALLOWED_CATEGORIES:
            return jsonify({"error": f"category must be one of {ALLOWED_CATEGORIES}"}), 400
        update_data["category"] = cat

    if "description" in data:
        update_data["description"] = data["description"].strip() if data["description"] else None

    if "pack_size" in data:
        update_data["pack_size"] = data["pack_size"]

    if "pack_uom_id" in data:
        update_data["pack_uom_id"] = data["pack_uom_id"]

    try:
        result = supabase.table("products")\
            .update(update_data).eq("product_id", product_id).execute()
        return jsonify(result.data[0])
    except Exception as e:
        return jsonify({"error": str(e)}), 400


# DELETE /api/products/<id> — delete a product
# Database will block if product appears in any order (ON DELETE RESTRICT)
@products_bp.route("/<int:product_id>", methods=["DELETE"])
def delete(product_id):
    try:
        supabase.table("products")\
            .delete().eq("product_id", product_id).execute()
        return jsonify({"message": "Product deleted successfully"})
    except Exception as e:
        return jsonify({"error": str(e)}), 400