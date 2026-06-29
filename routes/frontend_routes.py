# frontend_routes.py
# Place this in backend/routes/
# Serves all HTML pages using Flask Jinja2 templates

from flask import Blueprint, render_template, redirect

frontend_bp = Blueprint("frontend", __name__)

# ── LOGIN ─────────────────────────────────────────────────────────
@frontend_bp.route("/login")
def login():
    return render_template("login.html")

# ── DASHBOARD ─────────────────────────────────────────────────────
@frontend_bp.route("/")
@frontend_bp.route("/dashboard")
def dashboard():
    return render_template("pages/index.html", active_page="dashboard")



# ── INVENTORY SECTION ─────────────────────────────────────────────
@frontend_bp.route("/products")
def products():
    return render_template("pages/products.html", active_page="products")

@frontend_bp.route("/inventory")
def inventory():
    return render_template("pages/inventory.html", active_page="inventory")

@frontend_bp.route("/uom")
def uom():
    return render_template("pages/uom.html", active_page="uom")

@frontend_bp.route("/purchase-orders")
def purchase_orders():
    return render_template("pages/purchase_orders.html", active_page="purchase_orders")

# ── SUPPLIERS SECTION ─────────────────────────────────────────────
@frontend_bp.route("/suppliers")
def suppliers():
    return render_template("pages/suppliers.html", active_page="suppliers")


# ── SALES SECTION ─────────────────────────────────────────────────
@frontend_bp.route("/orders")
def orders():
    return render_template("pages/orders.html", active_page="orders")

@frontend_bp.route("/payments")
def payments():
    return render_template("pages/payments.html", active_page="payments")

@frontend_bp.route("/customers")
def customers():
    return render_template("pages/customers.html", active_page="customers")

@frontend_bp.route("/customer-udhar")
def customer_udhar():
    return render_template("pages/customer_udhar.html", active_page="customer_udhar")

# ── REPORTS ───────────────────────────────────────────────────────
@frontend_bp.route("/ai-report")
def ai_report():
    return render_template("pages/ai_report.html", active_page="ai_report")