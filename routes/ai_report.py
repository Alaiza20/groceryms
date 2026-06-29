# ================================================================
# routes/ai_report.py — AI Business Assistant routes
# Reads live data from all 12 tables
# Sends to Claude API — returns plain English recommendations
# No database table needed — purely a read and analyze service
# ================================================================

from flask import Blueprint, jsonify, request
from config import supabase
import anthropic
import os

ai_report_bp = Blueprint("ai", __name__)


def gather_store_data():
    """Read live data from all key tables for AI analysis"""

    # Fetch all needed data
    products  = supabase.table("products").select("*").execute().data
    inventory = supabase.table("inventory")        .select("*, products(product_name,category,base_uom:uom!fk_products_base_uom(uom_name))")        .execute().data
    orders        = supabase.table("orders").select("*").execute().data
    order_details = supabase.table("order_details")        .select("*, products(product_name)").execute().data
    payments      = supabase.table("payments").select("*").execute().data
    customers     = supabase.table("customers")        .select("*").eq("customer_type", "regular").execute().data
    customer_udhar = supabase.table("customer_udhar")        .select("*, customers(name,phone)")        .in_("status", ["pending", "partial"]).execute().data
    supplier_udhar = supabase.table("supplier_udhar")        .select("*, suppliers(name)")        .in_("status", ["pending", "partial"]).execute().data

    # Find low stock items — quantity at or below minimum
    low_stock = [
        {
            "product":   i["products"]["product_name"] if i.get("products") else "Unknown",
            "available": i["quantity_available"],
            "minimum":   i["minimum_stock_level"],
            "reorder":   i["reorder_quantity"],
            "unit":      i["products"]["base_uom"]["uom_name"]
                         if i.get("products") and i["products"].get("base_uom") else "units"
        }
        for i in inventory
        if float(i["quantity_available"]) <= float(i["minimum_stock_level"])
    ]

    # Calculate total revenue collected
    total_revenue = sum(float(p["amount_paid"]) for p in payments)

    # Find top and slow selling products
    sales_map = {}
    for item in order_details:
        name = item["products"]["product_name"] if item.get("products") else "Unknown"
        sales_map[name] = sales_map.get(name, 0) + float(item["quantity"])

    top_products  = sorted(sales_map.items(), key=lambda x: x[1], reverse=True)[:5]
    slow_products = sorted(sales_map.items(), key=lambda x: x[1])[:3] if sales_map else []

    # Udhar totals
    total_customer_udhar = sum(float(u["amount"]) for u in customer_udhar)
    total_supplier_udhar = sum(float(u["amount"]) for u in supplier_udhar)

    return {
        "total_products":        len(products),
        "total_customers":       len(customers),
        "total_orders":          len(orders),
        "total_revenue":         total_revenue,
        "low_stock_items":       low_stock,
        "top_products":          [{"name": k, "qty": v} for k, v in top_products],
        "slow_products":         [{"name": k, "qty": v} for k, v in slow_products],
        "customer_udhar_total":  total_customer_udhar,
        "supplier_udhar_total":  total_supplier_udhar,
        "pending_customer_udhar": len(customer_udhar),
        "pending_supplier_udhar": len(supplier_udhar)
    }


# GET /api/ai/report — full 4-section AI analysis
@ai_report_bp.route("/report", methods=["GET"])
def generate_report():
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return jsonify({"error": "ANTHROPIC_API_KEY not set in .env"}), 500

    try:
        data = gather_store_data()
    except Exception as e:
        return jsonify({"error": f"Failed to fetch store data: {str(e)}"}), 500

    # Build prompt with all live store data
    prompt = f"""
You are an intelligent business advisor for a small Pakistani grocery store.
Analyse this real store data and give specific actionable recommendations.
Be direct and practical. Mention actual product names and numbers.
Write in plain English. Use simple numbered lists.

LIVE STORE DATA:
- Total products: {data['total_products']}
- Total regular customers: {data['total_customers']}
- Total orders: {data['total_orders']}
- Total revenue collected: PKR {data['total_revenue']:,.0f}
- Customer udhar outstanding: PKR {data['customer_udhar_total']:,.0f}
- Supplier udhar outstanding: PKR {data['supplier_udhar_total']:,.0f}

LOW STOCK ITEMS: {data['low_stock_items']}
TOP SELLING: {data['top_products']}
SLOW MOVING: {data['slow_products']}

Generate response with exactly four sections:
URGENT ACTIONS — 3 to 5 things to do today
RESTOCK RECOMMENDATIONS — what to order and how much
DISCOUNT AND OFFER RECOMMENDATIONS — based on slow products and customers
REVENUE OPPORTUNITY SUMMARY — 2 to 3 sentences on biggest profit opportunity
"""

    try:
        client  = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1500,
            messages=[{"role": "user", "content": prompt}]
        )
        return jsonify({
            "report":        message.content[0].text,
            "data_snapshot": data
        })
    except Exception as e:
        return jsonify({"error": f"AI API failed: {str(e)}"}), 500


# POST /api/ai/chat — follow-up questions with live data as context
@ai_report_bp.route("/chat", methods=["POST"])
def chat():
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return jsonify({"error": "ANTHROPIC_API_KEY not set in .env"}), 500

    body     = request.get_json()
    question = body.get("question", "").strip()
    history  = body.get("history", [])

    if not question:
        return jsonify({"error": "question is required"}), 400

    try:
        data = gather_store_data()
    except Exception as e:
        return jsonify({"error": f"Failed to fetch store data: {str(e)}"}), 500

    # System prompt includes live data snapshot
    system_prompt = f"""You are an intelligent business advisor for a small Pakistani grocery store.
Answer based on this live store data. Be concise and practical. Under 150 words.

STORE DATA:
- Revenue: PKR {data['total_revenue']:,.0f} | Orders: {data['total_orders']}
- Low stock: {data['low_stock_items']}
- Top products: {data['top_products']}
- Customer udhar: PKR {data['customer_udhar_total']:,.0f}
- Supplier udhar: PKR {data['supplier_udhar_total']:,.0f}"""

    # Include last 6 messages for conversation context
    messages = []
    for h in history[-6:]:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": question})

    try:
        client  = anthropic.Anthropic(api_key=api_key)
        message = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=400,
            system=system_prompt,
            messages=messages
        )
        return jsonify({"answer": message.content[0].text})
    except Exception as e:
        return jsonify({"error": f"AI API failed: {str(e)}"}), 500