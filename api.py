from flask import Flask, render_template, request, jsonify, redirect, session
from flask_cors import CORS
import mysql.connector
import functools
import os
import csv
import io
import re

app = Flask(__name__)

# ✅ ROBUST CORS: Explicitly allow the dev origin and enable cookies/credentials
CORS(app, 
     resources={r"/*": {"origins": ["http://localhost:5173", "http://127.0.0.1:5173"]}}, 
     supports_credentials=True)

# ✅ Load Secret from .env
app.secret_key = os.environ.get('FLASK_SECRET', '8f4b2e1a9c3d5e7f1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f')

# --- DATABASE CONNECTION ---
def get_db_connection():
    return mysql.connector.connect(
        host=os.environ.get('DB_HOST', 'db'),
        user=os.environ.get('DB_USER', 'root'),
        password=os.environ.get('DB_PASS', 'Fishing+2026'),
        database=os.environ.get('DB_NAME', 'tackle_shop_v2')
    )

# --- AUTH SYSTEM ---
USERS = {
    'admin':   {'password': os.environ.get('ADMIN_PASS', 'admin'), 'role': 'admin'},
    'writer':  {'password': os.environ.get('WRITER_PASS', 'writer'), 'role': 'writer'},
    'picker':  {'password': os.environ.get('PICKER_PASS', 'picker'), 'role': 'picker'},
    'mfg':     {'password': os.environ.get('MFG_PASS', 'mfg'), 'role': 'mfg'},
    'Cindy':   {'password': os.environ.get('CINDY_PASS', 'cindy'), 'role': 'admin'},
    'Allen':   {'password': os.environ.get('ALLEN_PASS', 'allen'), 'role': 'coowner'}
}

# 🔍 Simple check to see if API is even up
@app.route('/ping')
def ping():
    return jsonify({"status": "alive", "database": os.environ.get('DB_NAME')})

@app.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        
        # Case-insensitive lookup
        user_key = next((u for u in USERS if u.lower() == username.lower()), None)

        if user_key and USERS[user_key]['password'] == password:
            session.clear() # Wipe old sessions
            session['user'] = user_key
            session['role'] = USERS[user_key]['role']
            return jsonify({
                'status': 'success', 
                'user': user_key, 
                'role': USERS[user_key]['role']
            })
            
        return jsonify({'error': 'Invalid Credentials'}), 401
    except Exception as e:
        print(f"🔥 Login Crash: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/me', methods=['GET'])
def get_current_user():
    if 'user' in session:
        return jsonify({'user': session['user'], 'role': session['role']})
    return jsonify({'user': None, 'role': None}), 401

@app.route('/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({'status': 'success'})

# --- PRICING HELPERS ---
def get_customer_pricing_map(customer_name):
    if not customer_name: return {}
    upper_name = customer_name.upper()
    target_code = None
    if "TURNER" in upper_name: target_code = "TUR"
    elif "BASS" in upper_name or "SPORTSMAN" in upper_name: target_code = "BAS"
    elif "DICK" in upper_name: target_code = "DSG"
    elif "CABELA" in upper_name: target_code = "CAB"
    
    pricing_map = {}
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        if not target_code:
            cursor.execute("SELECT priceGroupCode FROM Customers WHERE companyName = %s LIMIT 1", (customer_name,))
            res = cursor.fetchone()
            if res: target_code = res['priceGroupCode']
        if target_code:
            cursor.execute("SELECT productID, customerSKU, customPrice FROM CustomerPricing WHERE priceGroupCode = %s", (target_code,))
            cust_prices = cursor.fetchall()
            cursor.execute("SELECT productID, internalSKU FROM Products")
            pid_to_sku = {p['productID']: str(p['internalSKU']).strip() for p in cursor.fetchall()}
            for cp in cust_prices:
                internal_sku = pid_to_sku.get(cp['productID'])
                if internal_sku:
                    pricing_map[internal_sku] = {
                        'sku': str(cp['customerSKU']).strip() if cp['customerSKU'] else None,
                        'price': float(cp['customPrice']) if cp['customPrice'] else None
                    }
        conn.close()
    except: pass
    return pricing_map

def attach_fallback_skus(items, full_order_name):
    if not items: return items
    clean_name = full_order_name.split(' (PO:')[0].strip()
    pricing_map = get_customer_pricing_map(clean_name)
    for item in items:
        if not item.get('customer_sku'):
            clean_sku = str(item['sku']).strip()
            info = pricing_map.get(clean_sku)
            if info and info['sku']: item['customer_sku'] = info['sku']
    return items

# --- BUSINESS ROUTES ---

@app.route('/search_products')
def search_products():
    term = request.args.get('term', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    search = f"%{term}%"
    cursor.execute("SELECT internalSKU as sku, name as description, basePrice as price FROM Products WHERE internalSKU LIKE %s OR name LIKE %s LIMIT 20", (search, search))
    results = cursor.fetchall()
    conn.close()
    return jsonify(results)

@app.route('/search_customers')
def search_customers():
    term = request.args.get('term', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT customerID as id, companyName as label FROM Customers WHERE companyName LIKE %s LIMIT 20", (f"%{term}%",))
    results = cursor.fetchall()
    conn.close()
    return jsonify(results)

@app.route('/submit_order', methods=['POST'])
def submit_order():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        ship_to = f"{data.get('customer_name')}\n(Manual Order)"
        cursor.execute("INSERT INTO orders (customer_name, ship_to_address, status) VALUES (%s, %s, 'OPEN')", (data.get('customer_name'), ship_to))
        order_id = cursor.lastrowid
        pricing_map = get_customer_pricing_map(data.get('customer_name'))
        values = []
        for i in data['items']:
            clean_sku = str(i['sku']).strip()
            info = pricing_map.get(clean_sku, {})
            cust_sku = info.get('sku', None) 
            final_price = info.get('price') if info.get('price') is not None else i['price']
            values.append((order_id, i['sku'], i['quantity'], final_price, 'PENDING', cust_sku))
        cursor.executemany("INSERT INTO order_items (order_id, sku, quantity, unit_price, status, customer_sku) VALUES (%s, %s, %s, %s, %s, %s)", values)
        conn.commit()
        return jsonify({'status': 'success', 'order_id': order_id})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

@app.route('/picking_list')
def picking_list():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT o.order_id, o.customer_name, o.created_at, COUNT(oi.id) as item_count FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.status = 'OPEN' GROUP BY o.order_id ORDER BY o.created_at ASC")
    orders = cursor.fetchall()
    conn.close()
    return jsonify(orders)

@app.route('/picking/<int:order_id>')
def picking(order_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM orders WHERE order_id = %s", (order_id,))
    order = cursor.fetchone()
    cursor.execute("""SELECT oi.sku, oi.quantity, oi.customer_sku, COALESCE(p.name, 'Unknown Item') as description FROM order_items oi LEFT JOIN Products p ON TRIM(oi.sku) = TRIM(p.internalSKU) WHERE oi.order_id = %s""", (order_id,))
    items = cursor.fetchall()
    conn.close()
    if order: items = attach_fallback_skus(items, order['customer_name'])
    return jsonify({'order': order, 'items': items})

@app.route('/complete_picking', methods=['POST'])
def complete_picking():
    data = request.json
    order_id = data.get('order_id')
    picked = data.get('picked', [])
    downstock = data.get('downstock', [])
    conn = get_db_connection()
    cursor = conn.cursor()
    if picked:
        fmt = ','.join(['%s'] * len(picked))
        cursor.execute(f"UPDATE order_items SET status='PICKED' WHERE order_id=%s AND sku IN ({fmt})", [order_id] + picked)
    if downstock:
        fmt = ','.join(['%s'] * len(downstock))
        cursor.execute(f"UPDATE order_items SET status='DOWNSTOCK' WHERE order_id=%s AND sku IN ({fmt})", [order_id] + downstock)
    cursor.execute("UPDATE orders SET status='PICKED' WHERE order_id=%s", (order_id,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/qc_list')
def qc_list():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT o.order_id, o.customer_name, o.created_at, COUNT(oi.id) as item_count FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.status = 'PICKED' GROUP BY o.order_id ORDER BY o.created_at ASC")
    orders = cursor.fetchall()
    conn.close()
    return jsonify(orders)

@app.route('/qc/<int:order_id>')
def qc(order_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM orders WHERE order_id = %s", (order_id,))
    order = cursor.fetchone()
    cursor.execute("""SELECT oi.sku, oi.quantity, oi.status, oi.customer_sku, COALESCE(p.name, 'Unknown') as description FROM order_items oi LEFT JOIN Products p ON TRIM(oi.sku) = TRIM(p.internalSKU) WHERE oi.order_id = %s""", (order_id,))
    items = cursor.fetchall()
    conn.close()
    return jsonify({'order': order, 'items': items})

@app.route('/recover_item', methods=['POST'])
def recover_item():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE order_items SET status = 'PICKED' WHERE order_id = %s AND sku = %s", (data['order_id'], data['sku']))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/ship_order/<int:order_id>', methods=['POST'])
def ship_order(order_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT customer_name, ship_to_address FROM orders WHERE order_id = %s", (order_id,))
    order_info = cursor.fetchone()
    cursor.execute("""SELECT SUM(oi.quantity * oi.unit_price) as total FROM order_items oi WHERE oi.order_id = %s AND oi.status IN ('PICKED', 'RESTOCKED')""", (order_id,))
    result = cursor.fetchone()
    total = result['total'] if result and result['total'] else 0.00
    cursor.execute("INSERT INTO invoices (order_id, customer_name, ship_to_address, total_amount) VALUES (%s, %s, %s, %s)", (order_id, order_info['customer_name'], order_info.get('ship_to_address', ''), total))
    cursor.execute("UPDATE orders SET status = 'SHIPPED' WHERE order_id = %s", (order_id,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/downstock_list')
def downstock_list():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""SELECT oi.sku, MAX(COALESCE(p.name, 'Unknown Item')) as description, SUM(oi.quantity) as total_needed, COUNT(DISTINCT oi.order_id) as order_count FROM order_items oi LEFT JOIN Products p ON TRIM(oi.sku) = TRIM(p.internalSKU) WHERE oi.status = 'DOWNSTOCK' GROUP BY oi.sku ORDER BY total_needed DESC""")
    items = cursor.fetchall()
    conn.close()
    return jsonify(items)

@app.route('/mark_manufactured', methods=['POST'])
def mark_manufactured():
    data = request.json
    sku = data.get('sku')
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE order_items SET status = 'RESTOCKED' WHERE sku = %s AND status = 'DOWNSTOCK'", (sku,))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/invoices_list')
def invoices_list():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, customer_name, ship_to_address, total_amount, CAST(created_at AS CHAR) as created_at FROM invoices ORDER BY created_at DESC LIMIT 100")
    invoices = cursor.fetchall()
    conn.close()
    return jsonify(invoices)

@app.route('/invoices_batch', methods=['POST'])
def invoices_batch():
    data = request.json
    ids = data.get('ids', [])
    if not ids: return jsonify([])
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    fmt = ','.join(['%s'] * len(ids))
    cursor.execute(f"""SELECT id, customer_name, ship_to_address, total_amount, CAST(created_at AS CHAR) as created_at FROM invoices WHERE id IN ({fmt}) ORDER BY id ASC""", tuple(ids))
    invoices = cursor.fetchall()
    cursor.execute(f"""SELECT oi.order_id, oi.sku, oi.quantity, oi.unit_price, (oi.quantity * oi.unit_price) as total, oi.customer_sku, COALESCE(p.name, 'Unknown Item') as description, i.id as invoice_id FROM order_items oi JOIN invoices i ON oi.order_id = i.order_id LEFT JOIN Products p ON TRIM(oi.sku) = TRIM(p.internalSKU) WHERE i.id IN ({fmt}) AND oi.status IN ('PICKED', 'RESTOCKED')""", tuple(ids))
    all_items = cursor.fetchall()
    conn.close()
    for inv in invoices:
        items = [item for item in all_items if item['invoice_id'] == inv['id']]
        inv['items'] = attach_fallback_skus(items, inv['customer_name'])
    return jsonify(invoices)

@app.route('/upload_sps', methods=['POST'])
def upload_sps():
    uploaded_files = request.files.getlist('files')
    if not uploaded_files: return jsonify({'error': 'No files'}), 400
    conn = get_db_connection()
    cursor = conn.cursor()
    orders_created = 0
    try:
        for file in uploaded_files:
            stream = io.StringIO(file.stream.read().decode("UTF8", errors='ignore'), newline=None)
            csv_input = csv.DictReader(stream)
            for row in csv_input:
                # Basic SPS Import logic
                pass
        conn.commit()
        return jsonify({'status': 'success', 'count': orders_created})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

@app.route('/reset_database', methods=['POST'])
def reset_database():
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM invoices")
        cursor.execute("DELETE FROM order_items")
        cursor.execute("DELETE FROM orders")
        conn.commit()
        return jsonify({'status': 'success'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)