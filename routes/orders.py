# ================================================================
# routes/orders.py — Order management routes
# Creates orders with line items and deducts inventory
# This is a walk-in store system — no delivery charges
# ================================================================

from flask import Blueprint, jsonify, request
from config import supabase

orders_bp = Blueprint("orders", __name__)


# GET /api/orders/ — returns all orders newest first
@orders_bp.route("/", methods=["GET"])
def get_all():
    result = supabase.table("orders")\
        .select("*, customers(name,phone)")\
        .order("created_at", desc=True).execute()
    return jsonify(result.data)


# GET /api/orders/<id> — single order with items, payments, remaining balance
@orders_bp.route("/<int:order_id>", methods=["GET"])
def get_one(order_id):
    order = supabase.table("orders")\
        .select("*, customers(name,phone)")\
        .eq("order_id", order_id).single().execute()
    details = supabase.table("order_details")\
        .select("*, products(product_name)")\
        .eq("order_id", order_id).execute()
    payments = supabase.table("payments")\
        .select("*").eq("order_id", order_id).execute()
    total_paid = sum(float(p["amount_paid"]) for p in payments.data)
    remaining  = float(order.data["total_amount"]) - total_paid
    return jsonify({
        "order":    order.data,
        "items":    details.data,
        "payments": payments.data,
        "summary": {
            "total_amount": order.data["total_amount"],
            "total_paid":   total_paid,
            "remaining":    remaining
        }
    })


# POST /api/orders/ — create order with line items
# Validates stock, freezes prices at time of sale, deducts inventory
@orders_bp.route("/", methods=["POST"])
def create():
    data        = request.get_json()
    customer_id = data.get("customer_id")
    items       = data.get("items", [])
    notes       = data.get("notes")

    if not customer_id:
        return jsonify({"error": "customer_id is required"}), 400
    if not items:
        return jsonify({"error": "Order must have at least one item"}), 400

    subtotal        = 0
    processed_items = []

    for item in items:
        product_id = item.get("product_id")
        sale_type  = item.get("sale_type")
        quantity   = item.get("quantity")

        if not product_id or not sale_type or not quantity:
            return jsonify({"error": "Each item needs product_id, sale_type, quantity"}), 400
        if sale_type not in ["loose", "pack"]:
            return jsonify({"error": "sale_type must be loose or pack"}), 400
        if float(quantity) <= 0:
            return jsonify({"error": "quantity must be greater than zero"}), 400

        # Fetch product price from database
        product = supabase.table("products")\
            .select("price_per_base_unit,price_per_pack,pack_size")\
            .eq("product_id", product_id).single().execute()
        if not product.data:
            return jsonify({"error": f"Product {product_id} not found"}), 404

        pack_size = product.data.get("pack_size")
        quantity  = float(quantity)

        # Freeze price at time of sale for historical accuracy
        if sale_type == "pack":
            if not pack_size:
                return jsonify({"error": f"Product {product_id} has no pack option"}), 400
            unit_price_at_sale = float(product.data["price_per_pack"])
            pack_size_at_sale  = float(pack_size)
            inventory_deducted = quantity * float(pack_size)
        else:
            unit_price_at_sale = float(product.data["price_per_base_unit"])
            pack_size_at_sale  = None
            inventory_deducted = quantity

        subtotal += quantity * unit_price_at_sale

        # Check stock availability before saving
        inv = supabase.table("inventory")\
            .select("quantity_available")\
            .eq("product_id", product_id).single().execute()
        if not inv.data or float(inv.data["quantity_available"]) < inventory_deducted:
            return jsonify({"error": f"Insufficient stock for product {product_id}"}), 400

        processed_items.append({
            "product_id":         product_id,
            "sale_type":          sale_type,
            "quantity":           quantity,
            "pack_size_at_sale":  pack_size_at_sale,
            "unit_price_at_sale": unit_price_at_sale,
            "inventory_deducted": inventory_deducted
        })

    # Total = subtotal only — no delivery charge (walk-in store)
    total_amount = subtotal

    try:
        # Create order header
        order_result = supabase.table("orders").insert({
            "customer_id":  customer_id,
            "total_amount": total_amount,
            "order_status": "pending",
            "notes":        notes
        }).execute()

        order_id = order_result.data[0]["order_id"]

        # Insert line items and deduct inventory
        for item in processed_items:
            item["order_id"] = order_id
            supabase.table("order_details").insert(item).execute()
            inv = supabase.table("inventory")\
                .select("quantity_available")\
                .eq("product_id", item["product_id"]).single().execute()
            new_qty = float(inv.data["quantity_available"]) - item["inventory_deducted"]
            supabase.table("inventory").update({
                "quantity_available": new_qty
            }).eq("product_id", item["product_id"]).execute()

        return jsonify({
            "order":        order_result.data[0],
            "subtotal":     subtotal,
            "total_amount": total_amount
        }), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 400


# PUT /api/orders/<id> — update order customer or status
@orders_bp.route("/<int:order_id>", methods=["PUT"])
def update(order_id):
    data        = request.get_json()
    update_data = {}

    if "customer_id" in data:
        update_data["customer_id"] = data["customer_id"]
    if "order_status" in data:
        update_data["order_status"] = data["order_status"]

    if not update_data:
        return jsonify({"error": "Nothing to update"}), 400

    try:
        result = supabase.table("orders")\
            .update(update_data)\
            .eq("order_id", order_id).execute()
        return jsonify(result.data[0])
    except Exception as e:
        return jsonify({"error": str(e)}), 400

# DELETE /api/orders/<id> — delete incomplete order and restore inventory
@orders_bp.route("/<int:order_id>", methods=["DELETE"])
def delete(order_id):
    order = supabase.table("orders")\
        .select("order_status").eq("order_id", order_id).single().execute()
    if not order.data:
        return jsonify({"error": "Order not found"}), 404

    # Only allow deleting pending orders
    # Partial and paid orders have payment records — cannot delete
    if order.data["order_status"] not in ["pending"]:
        return jsonify({"error": "Only pending orders with no payments can be deleted"}), 400

    # Restore inventory for each item
    details = supabase.table("order_details")\
        .select("product_id,inventory_deducted")\
        .eq("order_id", order_id).execute()
    for item in details.data:
        inv = supabase.table("inventory")\
            .select("quantity_available")\
            .eq("product_id", item["product_id"]).single().execute()
        restored = float(inv.data["quantity_available"]) + float(item["inventory_deducted"])
        supabase.table("inventory").update({
            "quantity_available": restored
        }).eq("product_id", item["product_id"]).execute()

    # Delete order records
    supabase.table("order_details").delete().eq("order_id", order_id).execute()
    supabase.table("orders").delete().eq("order_id", order_id).execute()

    return jsonify({"message": "Incomplete order deleted and inventory restored"})