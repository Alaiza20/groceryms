from flask import Blueprint, jsonify, request
from config import supabase
from datetime import datetime, timezone

inventory_bp = Blueprint("inventory", __name__)


# ── GET all inventory with product details ────────────────────────
@inventory_bp.route("/", methods=["GET"])
def get_all():
    result = supabase.table("inventory") \
        .select("*, products(product_name, category, price_per_base_unit, pack_size, base_uom:uom!fk_products_base_uom(uom_name, uom_symbol))") \
        .order("inventory_id") \
        .execute()
    return jsonify(result.data)


# ── GET low stock items only ──────────────────────────────────────
# FIX: Only flag as low stock when minimum_stock_level > 0
#      AND quantity_available <= minimum_stock_level
#      When both are 0 (new product) → NOT low stock
@inventory_bp.route("/low-stock", methods=["GET"])
def get_low_stock():
    result = supabase.table("inventory") \
        .select("*, products(product_name, category, price_per_base_unit, base_uom:uom!fk_products_base_uom(uom_name, uom_symbol))") \
        .execute()

    low_stock = [
        item for item in result.data
        if float(item["minimum_stock_level"]) > 0
        and float(item["quantity_available"]) <= float(item["minimum_stock_level"])
    ]
    return jsonify(low_stock)


# ── PUT update stock settings (minimum level and reorder qty) ─────
@inventory_bp.route("/<int:inventory_id>", methods=["PUT"])
def update(inventory_id):
    data = request.get_json()
    update_data = {}

    if "minimum_stock_level" in data:
        val = float(data["minimum_stock_level"])
        if val < 0:
            return jsonify({"error": "minimum_stock_level cannot be negative"}), 400
        update_data["minimum_stock_level"] = val

    if "reorder_quantity" in data:
        val = float(data["reorder_quantity"])
        if val < 0:
            return jsonify({"error": "reorder_quantity cannot be negative"}), 400
        update_data["reorder_quantity"] = val

    result = supabase.table("inventory") \
        .update(update_data) \
        .eq("inventory_id", inventory_id) \
        .execute()

    return jsonify(result.data[0])


# ── POST receive stock ────────────────────────────────────────────
# Converts packs to base units if needed
# Saves purchase order record automatically
# Updates inventory quantity_available
@inventory_bp.route("/receive", methods=["POST"])
def receive_stock():
    data = request.get_json()

    inventory_id   = data.get("inventory_id")
    quantity_input = data.get("quantity_received")
    receive_type   = data.get("receive_type", "loose")   # loose or pack
    cost_per_unit  = data.get("cost_per_unit")
    min_stock      = data.get("minimum_stock_level")
    notes          = data.get("notes")

    # Validation
    if not inventory_id:
        return jsonify({"error": "inventory_id is required"}), 400
    if not quantity_input or float(quantity_input) <= 0:
        return jsonify({"error": "quantity must be greater than zero"}), 400

    quantity_input = float(quantity_input)
    cost_per_unit  = float(cost_per_unit) if cost_per_unit is not None else 0.0

    # Fetch inventory record with product info
    inv = supabase.table("inventory") \
        .select("*, products(product_id, product_name, pack_size)") \
        .eq("inventory_id", inventory_id) \
        .single() \
        .execute()

    if not inv.data:
        return jsonify({"error": "Inventory record not found"}), 404

    product    = inv.data.get("products", {})
    product_id = product.get("product_id")
    pack_size  = product.get("pack_size")

    # Convert packs to base units if receive_type is pack
    if receive_type == "pack" and pack_size:
        quantity_in_base   = quantity_input * float(pack_size)
        pack_size_received = float(pack_size)
        cost_per_base      = cost_per_unit / float(pack_size) if cost_per_unit else 0.0
    else:
        quantity_in_base   = quantity_input
        pack_size_received = None
        cost_per_base      = cost_per_unit

    # Save purchase order record (stock history)
    # supplier_id is optional in receive modal — can be null
    supplier_id = data.get("supplier_id")
    if supplier_id and product_id:
        try:
            supabase.table("purchase_orders").insert({
                "supplier_id":        supplier_id,
                "product_id":         product_id,
                "quantity_received":  quantity_in_base,
                "pack_size_received": pack_size_received,
                "cost_per_unit":      cost_per_base,
                "notes":              notes
            }).execute()
        except Exception:
            pass  # purchase order record is optional — do not block stock update

    # Update inventory quantity
    current_qty = float(inv.data["quantity_available"])
    new_qty     = current_qty + quantity_in_base

    update_payload = {
        "quantity_available": new_qty,
        "last_updated":       datetime.now(timezone.utc).isoformat()
    }

    # Also update minimum stock level if owner changed it
    if min_stock is not None:
        min_val = float(min_stock)
        if min_val >= 0:
            update_payload["minimum_stock_level"] = min_val

    supabase.table("inventory") \
        .update(update_payload) \
        .eq("inventory_id", inventory_id) \
        .execute()

    return jsonify({
        "message":          "Stock received successfully",
        "product":          product.get("product_name", ""),
        "quantity_added":   quantity_in_base,
        "new_quantity":     new_qty
    }), 200