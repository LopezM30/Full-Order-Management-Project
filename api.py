from flask import Flask, render_template, request, jsonify, redirect, session
import mysql.connector
import functools
import os
from dotenv import load_dotenv
load_dotenv()  # Load environment variables from .env file

app = Flask(__name__)
app.secret_key = 'super_secret_fishing_key'

# USER DATABASE
USERS = {
    'admin':   {'password': os.getenv('ADMIN_PW'), 'role': 'admin'},
    'writer':  {'password': os.getenv('WRITER_PW'), 'role': 'writer'},
    'picker':  {'password': os.getenv('PICKER_PW'), 'role': 'picker'},
    'mfg':     {'password': os.getenv('MFG_PW'), 'role': 'mfg'},
    'Cindy':   {'password': os.getenv('CINDY_PW'), 'role': 'Cindy'}
}

# --- DATABASE CONNECTION ---
def get_db_connection():
    return mysql.connector.connect(
        host="db",
        user="root",
        password="Fishing+2026",
        database="tackle_shop"
    )

# --- SECURITY GUARD ---
def login_required(roles=None):
    def decorator(f):
        @functools.wraps(f)
        def wrapped(*args, **kwargs):
            if 'user' not in session:
                return redirect('/login')
            user_role = session.get('role')
            if user_role in ['admin', 'Cindy']:
                return f(*args, **kwargs)
            if roles and user_role not in roles:
                return render_template('dashboard.html', role=user_role, error="Access Denied")
            return f(*args, **kwargs)
        return wrapped
    return decorator

# ==========================================
# 0. CORE ROUTES
# ==========================================
@app.route('/')
def index(): return redirect('/dashboard')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if username in USERS and USERS[username]['password'] == password:
            session['user'] = username
            session['role'] = USERS[username]['role']
            return redirect('/dashboard')
        else:
            return render_template('login.html', error="Invalid Credentials")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.route('/dashboard')
@login_required()
def dashboard():
    return render_template('dashboard.html', role=session['role'])

# ==========================================
# 1. ORDER WRITER
# ==========================================
@app.route('/taker')
@login_required(roles=['writer', 'admin', 'Cindy'])
def taker(): return render_template('taker.html')

@app.route('/search_products', methods=['GET'])
@login_required(roles=['writer', 'admin', 'Cindy'])
def search_products():
    # Allow both 'term' and 'query' to work
    term = request.args.get('term') or request.args.get('query') or ''
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    sql = """
        SELECT DE_Products_Code as value, DE_Products_Desc as label, 
               DE_Products_Code as sku, DE_Products_Desc as description,
               COALESCE(Distributor_Price, MSRP, 0) as price
        FROM lead_masters.products_extended 
        WHERE DE_Products_Code LIKE %s OR DE_Products_Desc LIKE %s LIMIT 20
    """
    search_term = f"%{term}%"
    cursor.execute(sql, (search_term, search_term))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(results)

@app.route('/search_customers', methods=['GET'])
@login_required(roles=['writer', 'admin', 'Cindy'])
def search_customers():
    term = request.args.get('term') or request.args.get('query') or ''
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    # Using correct column DE_Customers_Name
    sql = """
        SELECT DE_Customers_CVNo as id, DE_Customers_Name as label, DE_Customers_Name as value 
        FROM lead_masters.customers 
        WHERE DE_Customers_Name LIKE %s LIMIT 20
    """
    cursor.execute(sql, (f"%{term}%",))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(results)

@app.route('/submit_order', methods=['POST'])
@login_required(roles=['writer', 'admin', 'Cindy'])
def submit_order():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("INSERT INTO orders (customer_name, status) VALUES (%s, 'OPEN')", (data.get('customer_name'),))
        new_order_id = cursor.lastrowid
        item_values = [(new_order_id, item['sku'], item['quantity'], 'PENDING') for item in data.get('items')]
        cursor.executemany("INSERT INTO order_items (order_id, sku, quantity, status) VALUES (%s, %s, %s, %s)", item_values)
        conn.commit()
        return jsonify({'status': 'success', 'order_id': new_order_id})
    except Exception as e:
        conn.rollback()
        return jsonify({'status': 'error', 'message': str(e)})
    finally:
        cursor.close()
        conn.close()

# ==========================================
# 2. PICKING & QC
# ==========================================
@app.route('/picking_list')
@login_required(roles=['picker', 'admin', 'Cindy'])
def picking_list():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT o.order_id, o.customer_name, o.created_at, COUNT(oi.id) as item_count FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.status = 'OPEN' GROUP BY o.order_id ORDER BY o.created_at ASC")
    orders = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('picking_list.html', orders=orders)

@app.route('/picking/<int:order_id>')
@login_required(roles=['picker', 'admin', 'Cindy'])
def picking(order_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM orders WHERE order_id = %s", (order_id,))
    order = cursor.fetchone()
    cursor.execute("SELECT oi.sku, oi.quantity, p.DE_Products_Desc as description FROM tackle_shop.order_items oi LEFT JOIN lead_masters.products_extended p ON oi.sku = p.DE_Products_Code WHERE oi.order_id = %s", (order_id,))
    if order: order['items'] = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('picking.html', order=order)

@app.route('/complete_picking', methods=['POST'])
@login_required(roles=['picker', 'admin', 'Cindy'])
def complete_picking():
    data = request.json
    order_id = data.get('order_id')
    picked, downstock = data.get('picked'), data.get('downstock')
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
    cursor.close()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/qc_list')
@login_required(roles=['picker', 'admin', 'Cindy'])
def qc_list():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT o.order_id, o.customer_name, o.created_at, COUNT(oi.id) as item_count FROM orders o JOIN order_items oi ON o.order_id = oi.order_id WHERE o.status = 'PICKED' GROUP BY o.order_id ORDER BY o.created_at ASC")
    orders = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('qc_list.html', orders=orders)

@app.route('/qc/<int:order_id>')
@login_required(roles=['picker', 'admin', 'Cindy'])
def qc(order_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM orders WHERE order_id = %s", (order_id,))
    order = cursor.fetchone()
    cursor.execute("SELECT oi.sku, oi.quantity, oi.status, p.DE_Products_Desc as description FROM tackle_shop.order_items oi LEFT JOIN lead_masters.products_extended p ON oi.sku = p.DE_Products_Code WHERE oi.order_id = %s AND oi.status IN ('PICKED', 'DOWNSTOCK', 'RESTOCKED')", (order_id,))
    if order: order['items'] = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('qc.html', order=order)

@app.route('/recover_item', methods=['POST'])
@login_required(roles=['picker', 'admin', 'Cindy'])
def recover_item():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE order_items SET status = 'PICKED' WHERE order_id = %s AND sku = %s", (data['order_id'], data['sku']))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/ship_order/<int:order_id>', methods=['POST'])
@login_required(roles=['picker', 'admin', 'Cindy'])
def ship_order(order_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT SUM(oi.quantity * COALESCE(p.Distributor_Price, p.MSRP, 0)) as total, o.customer_name FROM tackle_shop.order_items oi JOIN lead_masters.products_extended p ON oi.sku = p.DE_Products_Code JOIN tackle_shop.orders o ON oi.order_id = o.order_id WHERE oi.order_id = %s AND oi.status = 'PICKED'", (order_id,))
    result = cursor.fetchone()
    total = result['total'] if result and result['total'] else 0.00
    cursor.execute("INSERT INTO invoices (order_id, customer_name, total_amount) VALUES (%s, %s, %s)", (order_id, result['customer_name'], total))
    cursor.execute("UPDATE orders SET status = 'SHIPPED' WHERE order_id = %s", (order_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect('/invoices')

# ==========================================
# 3. MANUFACTURING
# ==========================================
@app.route('/downstock')
@login_required(roles=['mfg', 'admin', 'Cindy'])
def downstock():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT oi.sku, MAX(p.DE_Products_Desc) as description, SUM(oi.quantity) as total_needed, COUNT(DISTINCT oi.order_id) as order_count FROM tackle_shop.order_items oi LEFT JOIN lead_masters.products_extended p ON oi.sku = p.DE_Products_Code WHERE oi.status = 'DOWNSTOCK' GROUP BY oi.sku ORDER BY total_needed DESC")
    items = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('downstock.html', items=items)

@app.route('/mark_manufactured', methods=['POST'])
@login_required(roles=['mfg', 'admin', 'Cindy'])
def mark_manufactured():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE order_items SET status = 'RESTOCKED' WHERE sku = %s AND status = 'DOWNSTOCK'", (data['sku'],))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({'status': 'success'})

# ==========================================
# 4. INVOICES
# ==========================================
@app.route('/invoices')
@login_required(roles=['picker', 'admin', 'Cindy'])
def invoices():
    search = request.args.get('search', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    if search:
        cursor.execute("SELECT * FROM invoices WHERE customer_name LIKE %s OR id = %s ORDER BY created_at DESC", (f"%{search}%", search))
    else:
        cursor.execute("SELECT * FROM invoices ORDER BY created_at DESC LIMIT 50")
    invoices = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('invoice_list.html', invoices=invoices, current_search=search)

@app.route('/print_batch', methods=['POST'])
@login_required(roles=['picker', 'admin', 'Cindy'])
def print_batch():
    ids = request.form.getlist('invoice_ids')
    if not ids: return redirect('/invoices')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    fmt = ','.join(['%s'] * len(ids))
    cursor.execute(f"SELECT * FROM invoices WHERE id IN ({fmt})", ids)
    invoices = cursor.fetchall()
    cursor.execute(f"SELECT i.id as invoice_id, oi.sku, oi.quantity, p.DE_Products_Desc, COALESCE(p.Distributor_Price, p.MSRP, 0) as price FROM invoices i JOIN order_items oi ON i.order_id = oi.order_id JOIN lead_masters.products_extended p ON oi.sku = p.DE_Products_Code WHERE i.id IN ({fmt}) AND oi.status = 'PICKED'", ids)
    all_items = cursor.fetchall()
    for inv in invoices:
        inv['items'] = [item for item in all_items if item['invoice_id'] == inv['id']]
    cursor.close()
    conn.close()
    return render_template('print_batch.html', invoices=invoices)

# ==========================================
# 5. PRICE MANAGER (FIXED)
# ==========================================
@app.route('/price_manager')
@login_required(roles=['admin'])
def price_manager(): return render_template('price_manager.html')

@app.route('/search_products_price', methods=['GET'])
@login_required(roles=['admin'])
def search_products_price():
    # FIX 1: Listen for BOTH term and query parameters
    query = request.args.get('term') or request.args.get('query') or ''
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    search = f"%{query}%"
    
    # FIX 2: Explicitly select Distributor_Price to ensure it exists in the result
    sql = """
        SELECT DE_Products_Code as sku, 
               DE_Products_Desc as description, 
               Distributor_Price as price 
        FROM lead_masters.products_extended 
        WHERE DE_Products_Code LIKE %s OR DE_Products_Desc LIKE %s 
        LIMIT 200
    """
    cursor.execute(sql, (search, search))
    results = cursor.fetchall()
    cursor.close()
    conn.close()
    return jsonify(results)

@app.route('/update_price_single', methods=['POST'])
@login_required(roles=['admin'])
def update_price_single():
    data = request.json
    sku = data.get('sku') or data.get('id')  # FIX 3: Accept sku OR id
    new_price = data.get('new_price')
    
    conn = get_db_connection()
    cursor = conn.cursor()
    # Explicitly updating Distributor_Price
    print(f"Updating SKU {sku} to {new_price}") # Debug logging
    cursor.execute("UPDATE lead_masters.products_extended SET Distributor_Price = %s WHERE DE_Products_Code = %s", (new_price, sku))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({'status': 'success', 'message': f"Updated {sku}"})

@app.route('/update_price_list', methods=['POST'])
@login_required(roles=['admin'])
def update_price_list():
    data = request.json
    skus = data.get('skus', [])
    multiplier = 1 + (float(data['percent']) / 100)
    conn = get_db_connection()
    cursor = conn.cursor()
    fmt = ','.join(['%s'] * len(skus))
    cursor.execute(f"UPDATE lead_masters.products_extended SET Distributor_Price = Distributor_Price * %s WHERE DE_Products_Code IN ({fmt})", [multiplier] + skus)
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({'status': 'success', 'message': f"Updated {len(skus)} items"})

@app.route('/update_price_bulk', methods=['POST'])
@login_required(roles=['admin'])
def update_price_bulk():
    data = request.json
    if data.get('mode') != 'all': return jsonify({'status': 'error'})
    multiplier = 1 + (float(data['percent']) / 100)
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE lead_masters.products_extended SET Distributor_Price = Distributor_Price * %s", (multiplier,))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({'status': 'success', 'message': "Updated ALL items"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
