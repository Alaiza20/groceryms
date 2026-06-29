# ================================================================
# routes/purchase_orders.py — Stock receiving history routes
# Records are created automatically by inventory/receive
# This file only provides read endpoints for viewing history
# ================================================================

from flask import Blueprint, jsonify
from config import supabase

purchase_orders_bp = Blueprint("purchase_orders", __name__)


# GET /api/purchase-orders/ — full stock history newest first
@purchase_orders_bp.route("/", methods=["GET"])
def get_all():
    result = supabase.table("purchase_orders")        .select("*, suppliers(name,category), products(product_name,base_uom:uom!fk_products_base_uom(uom_name,uom_symbol))")        .order("delivery_date", desc=True).execute()
    return jsonify(result.data)


# GET /api/purchase-orders/product/<id> — all deliveries for one product
# Shows owner: how much Rice was received and when
@purchase_orders_bp.route("/product/", methods=["GET"])
def get_by_product(product_id):
    result = supabase.table("purchase_orders")        .select("*, suppliers(name)")        .eq("product_id", product_id)        .order("delivery_date", desc=True).execute()
    return jsonify(result.data)


# GET /api/purchase-orders/supplier/<id> — all deliveries from one supplier
# Used for anti-corruption check: what did supplier deliver?
@purchase_orders_bp.route("/supplier/", methods=["GET"])
def get_by_supplier(supplier_id):
    result = supabase.table("purchase_orders")        .select("*, products(product_name)")        .eq("supplier_id", supplier_id)        .order("delivery_date", desc=True).execute()
    return jsonify(result.data)