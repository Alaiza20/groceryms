# app.py — updated to serve pages via Flask Jinja2 templates
import os
from flask import Flask, redirect
from flask_cors import CORS

# Import API blueprints
from routes.uom             import uom_bp
from routes.products        import products_bp
from routes.inventory       import inventory_bp
from routes.customers       import customers_bp
from routes.suppliers       import suppliers_bp
from routes.orders          import orders_bp
from routes.payments        import payments_bp
from routes.customer_udhar  import customer_udhar_bp
from routes.purchase_orders import purchase_orders_bp
from routes.dashboard       import dashboard_bp
from routes.ai_report       import ai_report_bp

# Import frontend blueprint
from routes.frontend_routes import frontend_bp

# ── IMPORTANT: tell Flask where templates are ─────────────────────
# Your templates folder is inside frontend/
BASE_DIR        = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_FOLDER = os.path.join(BASE_DIR, '..', 'frontend', 'templates')

app = Flask(__name__, template_folder=TEMPLATE_FOLDER)
CORS(app)

# ── Register API routes under /api ─────────────────────────────────
app.register_blueprint(uom_bp,               url_prefix='/api/uom')
app.register_blueprint(products_bp,          url_prefix='/api/products')
app.register_blueprint(inventory_bp,         url_prefix='/api/inventory')
app.register_blueprint(customers_bp,         url_prefix='/api/customers')
app.register_blueprint(suppliers_bp,         url_prefix='/api/suppliers')
app.register_blueprint(orders_bp,            url_prefix='/api/orders')
app.register_blueprint(payments_bp,          url_prefix='/api/payments')
app.register_blueprint(customer_udhar_bp,    url_prefix='/api/customer_udhar')

app.register_blueprint(purchase_orders_bp,   url_prefix='/api/purchase_orders')
app.register_blueprint(dashboard_bp,         url_prefix='/api/dashboard')
app.register_blueprint(ai_report_bp,         url_prefix='/api/ai')

# ── Register frontend routes under /app ───────────────────────────
app.register_blueprint(frontend_bp, url_prefix='/app')

# ── Root redirect ─────────────────────────────────────────────────
@app.route('/')
def root():
    return redirect('/app/login')

if __name__ == '__main__':
    # app.run(debug=True, port=5000)
    app.run(debug=False, port=5000)