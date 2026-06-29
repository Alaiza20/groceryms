# ================================================================
# routes/dashboard.py — Dashboard summary route
# Returns all dashboard data in one API call
# Daily revenue, monthly revenue, order counts, low stock, udhar
# ================================================================

from flask import Blueprint, jsonify
from config import supabase
from datetime import datetime, timezone

dashboard_bp = Blueprint("dashboard", __name__)


# GET /api/dashboard/ — all dashboard data in one response
@dashboard_bp.route("/", methods=["GET"])
def get_dashboard():
    now   = datetime.now(timezone.utc)
    today = now.date().isoformat()    # "2024-01-20"
    month = now.strftime("%Y-%m")    # "2024-01"

    # Fetch all orders once — filter in Python for efficiency
    all_orders = supabase.table("orders")        .select("order_id,total_amount,order_status,created_at")        .execute().data

    # Daily revenue — paid orders created today
    daily_orders  = [o for o in all_orders
                     if o["created_at"][:10] == today
                     and o["order_status"] == "paid"]
    daily_revenue = sum(float(o["total_amount"]) for o in daily_orders)

    # Monthly revenue — paid orders this month
    monthly_orders  = [o for o in all_orders
                       if o["created_at"][:7] == month
                       and o["order_status"] == "paid"]
    monthly_revenue = sum(float(o["total_amount"]) for o in monthly_orders)

    # Order counts by status
    status_counts = {}
    for o in all_orders:
        s = o["order_status"]
        status_counts[s] = status_counts.get(s, 0) + 1

    # Low stock items — quantity at or below minimum
    inventory = supabase.table("inventory")        .select("*, products(product_name,category)").execute().data
    low_stock = [i for i in inventory
                 if float(i["quantity_available"]) <= float(i["minimum_stock_level"])]

    # Total regular customers
    customers = supabase.table("customers")        .select("customer_id").eq("customer_type", "regular").execute().data

    # Recent 5 orders for activity feed
    recent_orders = supabase.table("orders")        .select("*, customers(name)")        .order("created_at", desc=True).limit(5).execute().data

    # Total customer udhar outstanding
    udhar = supabase.table("customer_udhar")        .select("amount").in_("status", ["pending", "partial"]).execute().data
    total_udhar = sum(float(u["amount"]) for u in udhar)

    return jsonify({
        "revenue": {
            "daily":   daily_revenue,
            "monthly": monthly_revenue
        },
        "orders": {
            "total":     len(all_orders),
            "pending":   status_counts.get("pending", 0),
            "partial":   status_counts.get("partial", 0),
            "paid":      status_counts.get("paid", 0),
            "cancelled": status_counts.get("cancelled", 0)
        },
        "inventory": {
            "low_stock_count": len(low_stock),
            "low_stock_items": low_stock
        },
        "customers": {
            "total_regular": len(customers)
        },
        "udhar": {
            "total_outstanding": total_udhar
        },
        "recent_orders": recent_orders
    })