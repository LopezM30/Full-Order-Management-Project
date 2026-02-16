from flask import Flask, render_template, request, jsonify, redirect, session
from flask_cors import CORS
import mysql.connector
import functools
import os
import csv
import io
import re

app = Flask(__name__)
# ✅ 1. ENABLE CORS
CORS(app, resources={r"/*": {"origins": "*"}})
app.secret_key = 'super_secret_fishing_key'

# --- DATABASE CONNECTION ---
def get_db_connection():
    return mysql.connector.connect(
        host="db",
        user="root",
        password="Fishing+2026",
        database="tackle_shop_v2"
    )

# --- ✅ SELF-HEALING DATABASE ---
def fix_database():
    print("🔧 Running Database Diagnostics...")
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        # 1. Orders & Invoices
        for table in ['orders', 'invoices']:
            cursor.execute(f"SHOW COLUMNS FROM {table} LIKE 'ship_to_address'")
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN ship_to_address TEXT")
        
        # 2. Order Items
        cursor.execute("SHOW COLUMNS FROM order_items LIKE 'customer_sku'")
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE order_items ADD COLUMN customer_sku TEXT")

        # 3. CUSTOMERS
        required_columns = [
            'customerID', 'priceGroupCode', 'companyName', 'contactName', 'email', 'phone', 
            'addressLine1', 'city', 'state', 'zipCode', 'routeID', 'netCode', 'oldCode'
        ]
        for col in required_columns:
            if col == 'customerID': continue
            cursor.execute(f"SHOW COLUMNS FROM Customers LIKE '{col}'")
            if not cursor.fetchone():
                cursor.execute(f"ALTER TABLE Customers ADD COLUMN {col} TEXT")

        conn.commit()
    except Exception as e: print(f"DB Error: {e}")
    finally: conn.close()

fix_database()

USERS = {'admin': {'password': 'admin', 'role': 'admin'}, 'writer': {'password': 'writer', 'role': 'writer'}, 'picker': {'password': 'picker', 'role': 'picker'}, 'mfg': {'password': 'mfg', 'role': 'mfg'}, 'Cindy': {'password': 'cindy', 'role': 'Cindy'}}

@app.route('/login', methods=['POST'])
def login():
    username = request.form.get('username')
    password = request.form.get('password')
    if username in USERS and USERS[username]['password'] == password:
        session['user'] = username
        return redirect('http://localhost:5173/')
    return jsonify({'error': 'Invalid Credentials'}), 401

# --- ✅ SMART PRICING LOOKUP (Now gets PRICE + SKU) ---
def get_customer_pricing_map(customer_name):
    """
    Returns: { 'InternalSKU': {'sku': 'CustSKU', 'price': 12.50} }
    """
    if not customer_name: return {}
    
    upper_name = customer_name.upper()
    target_code = None
    
    # 1. FORCE CODE BASED ON NAME
    if "TURNER" in upper_name: target_code = "TUR"
    elif "BASS" in upper_name or "SPORTSMAN" in upper_name: target_code = "BAS"
    elif "DICK" in upper_name: target_code = "DSG"
    elif "CABELA" in upper_name: target_code = "CAB"
    
    pricing_map = {}
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        
        # 2. Database Lookup if no forced code
        if not target_code:
            cursor.execute("SELECT priceGroupCode FROM Customers WHERE companyName = %s LIMIT 1", (customer_name,))
            result = cursor.fetchone()
            if result: target_code = result['priceGroupCode']
            
            if not target_code:
                cursor.execute("SELECT priceGroupCode FROM Customers WHERE companyName LIKE %s LIMIT 1", (f"%{customer_name}%",))
                result = cursor.fetchone()
                if result: target_code = result['priceGroupCode']

        # 3. Fetch Pricing Rules (Price + SKU)
        if target_code:
            # ✅ Grab customPrice too
            cursor.execute("SELECT productID, customerSKU, customPrice FROM CustomerPricing WHERE priceGroupCode = %s", (target_code,))
            cust_prices = cursor.fetchall()
            
            cursor.execute("SELECT productID, internalSKU FROM Products")
            products = cursor.fetchall()
            pid_to_sku = {p['productID']: str(p['internalSKU']).strip() for p in products}
            
            for cp in cust_prices:
                internal_sku = pid_to_sku.get(cp['productID'])
                if internal_sku:
                    pricing_map[internal_sku] = {
                        'sku': str(cp['customerSKU']).strip() if cp['customerSKU'] else None,
                        'price': float(cp['customPrice']) if cp['customPrice'] else None
                    }
                    
        conn.close()
    except Exception as e:
        print(f"Pricing Lookup Error: {e}")
        
    return pricing_map

def attach_fallback_skus(items, full_order_name):
    if not items: return items
    clean_name = full_order_name.split(' (PO:')[0].strip()
    pricing_map = get_customer_pricing_map(clean_name)
    
    for item in items:
        if not item.get('customer_sku'):
            clean_sku = str(item['sku']).strip()
            # Handle new map structure
            info = pricing_map.get(clean_sku)
            if info and info['sku']:
                item['customer_sku'] = info['sku']
    return items

# --- 1. ORDER WRITER ---
@app.route('/search_products', methods=['GET'])
def search_products():
    term = request.args.get('term', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    search = f"%{term}%"
    cursor.execute("SELECT internalSKU as sku, name as description, basePrice as price FROM Products WHERE internalSKU LIKE %s OR name LIKE %s LIMIT 20", (search, search))
    results = cursor.fetchall()
    conn.close()
    return jsonify(results)

@app.route('/search_customers', methods=['GET'])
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
        
        # ✅ LOOK UP PRICING & SKU
        pricing_map = get_customer_pricing_map(data.get('customer_name'))
        
        values = []
        for i in data['items']:
            clean_sku = str(i['sku']).strip()
            
            # Get info or empty dict
            info = pricing_map.get(clean_sku, {})
            
            # 1. Use Customer SKU if exists
            cust_sku = info.get('sku', None) 
            
            # 2. ✅ OVERRIDE PRICE if custom price exists
            final_price = info.get('price') if info.get('price') is not None else i['price']
            
            values.append((order_id, i['sku'], i['quantity'], final_price, 'PENDING', cust_sku))
            
        cursor.executemany("INSERT INTO order_items (order_id, sku, quantity, unit_price, status, customer_sku) VALUES (%s, %s, %s, %s, %s, %s)", values)
        conn.commit()
        return jsonify({'status': 'success', 'order_id': order_id})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

# --- 2. PICKING ---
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
    picked = data.get('picked')
    downstock = data.get('downstock')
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

# --- 3. QC ---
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

# --- 4. MFG ---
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

# --- 5. INVOICES ---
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

@app.route('/invoice/<int:invoice_id>')
def invoice_detail(invoice_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""SELECT id, customer_name, ship_to_address, total_amount, CAST(created_at AS CHAR) as created_at FROM invoices WHERE id = %s""", (invoice_id,))
    invoice = cursor.fetchone()
    items = []
    if invoice:
        cursor.execute("""SELECT oi.sku, oi.quantity, oi.unit_price, (oi.quantity * oi.unit_price) as total, oi.customer_sku, COALESCE(p.name, 'Unknown Item') as description FROM order_items oi LEFT JOIN Products p ON TRIM(oi.sku) = TRIM(p.internalSKU) WHERE oi.order_id = %s AND oi.status IN ('PICKED', 'RESTOCKED')""", (invoice['order_id'],))
        items = cursor.fetchall()
    conn.close()
    if invoice: items = attach_fallback_skus(items, invoice['customer_name'])
    return jsonify({'invoice': invoice, 'items': items})

# --- 6. IMPORT (ORDERS) ---
@app.route('/upload_sps', methods=['POST'])
def upload_sps():
    uploaded_files = request.files.getlist('files')
    target_code = request.form.get('customer_code', 'AUTO') 
    if not uploaded_files or uploaded_files[0].filename == '': return jsonify({'status': 'error', 'message': 'No files'}), 400
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    forced_name = None
    if target_code != 'AUTO':
        cursor.execute("SELECT companyName FROM Customers WHERE priceGroupCode = %s LIMIT 1", (target_code,))
        row = cursor.fetchone()
        if row: forced_name = row['companyName']
    cursor.close(); cursor = conn.cursor()
    orders_created = 0
    try:
        for file in uploaded_files:
            stream = io.StringIO(file.stream.read().decode("UTF8", errors='ignore'), newline=None)
            csv_input = csv.DictReader(stream)
            current_po, current_customer, current_ship_address = None, None, ""
            current_items = []
            def save_current_order():
                nonlocal orders_created
                if current_po and len(current_items) > 0:
                    full_name = f"{current_customer} (PO: {current_po})"
                    cursor.execute("INSERT INTO orders (customer_name, ship_to_address, status) VALUES (%s, %s, 'OPEN')", (full_name, current_ship_address))
                    new_id = cursor.lastrowid
                    item_values = [(new_id, i['sku'], i['qty'], i['price'], 'PENDING', i['cust_sku']) for i in current_items]
                    cursor.executemany("INSERT INTO order_items (order_id, sku, quantity, unit_price, status, customer_sku) VALUES (%s, %s, %s, %s, %s, %s)", item_values)
                    orders_created += 1
            for row in csv_input:
                record_type = row.get('Record Type', '').strip()
                if record_type == 'H':
                    save_current_order()
                    current_po = row.get('PO Number', 'UNKNOWN')
                    current_items = []
                    s_name = row.get('Ship To Name', '').strip(); s_addr1 = row.get('Ship To Address 1', '').strip(); s_addr2 = row.get('Ship To Address 2', '').strip()
                    s_city = row.get('Ship To City', '').strip(); s_state = row.get('Ship To State', '').strip(); s_zip = row.get('Ship to Zip', '').strip()
                    current_ship_address = f"{s_name}\n{s_addr1} {s_addr2}\n{s_city}, {s_state} {s_zip}"
                    if forced_name: current_customer = forced_name
                    else:
                        s_name_up = s_name.upper(); mark_up = row.get('Mark for Name', '').upper(); bill_up = row.get('Bill To Name', '').upper()
                        if 'DICK' in s_name_up or 'DICK' in mark_up or 'DICK' in bill_up: current_customer = "Dick's Sporting Goods"
                        elif 'BASS' in s_name_up or 'BASS' in mark_up or 'BASS' in bill_up or 'OUTDOOR' in s_name_up: current_customer = "Bass Pro Shops"
                        elif 'CABELA' in s_name_up: current_customer = "Cabela's"
                        elif 'TURNER' in s_name_up: current_customer = "Turner's"
                        else: current_customer = s_name or "Unknown Import"
                elif record_type == 'D':
                    raw_our_sku = row.get('Vendor Style', '').strip()
                    our_sku = re.sub(r'[a-zA-Z]', '', raw_our_sku)
                    their_sku = row.get('Buyers Catalog or Stock Keeping #', '').strip()
                    main_sku = our_sku if our_sku else (raw_our_sku if raw_our_sku else their_sku)
                    if main_sku: current_items.append({'sku': main_sku, 'cust_sku': their_sku, 'qty': int(float(row.get('Qty Ordered', '0'))), 'price': float(row.get('Unit Price', '0.00'))})
            save_current_order()
        conn.commit()
        return jsonify({'status': 'success', 'count': orders_created})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

# --- 7. RESET ---
@app.route('/reset_database', methods=['POST'])
def reset_database():
    conn = get_db_connection()
    cursor = conn.cursor()
    try: cursor.execute("DELETE FROM invoices"); cursor.execute("DELETE FROM order_items"); cursor.execute("DELETE FROM orders"); conn.commit(); return jsonify({'status': 'success'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

# ==========================================
# 8. PRODUCT MANAGER
# ==========================================
@app.route('/products_manager', methods=['GET'])
def products_manager():
    search = request.args.get('search', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    sql = "SELECT productID, internalSKU, name, basePrice FROM Products WHERE internalSKU LIKE %s OR name LIKE %s LIMIT 100"
    params = (f"%{search}%", f"%{search}%")
    cursor.execute(sql, params)
    products = cursor.fetchall()
    conn.close()
    return jsonify(products)

@app.route('/update_single_price', methods=['POST'])
def update_single_price():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE Products SET basePrice = %s WHERE internalSKU = %s", (data['price'], data['sku']))
    conn.commit()
    conn.close()
    return jsonify({'status': 'success'})

@app.route('/bulk_price_update', methods=['POST'])
def bulk_price_update():
    data = request.json
    percent = float(data.get('percent', 0))
    filter_text = data.get('filter', '').strip()
    if percent == 0: return jsonify({'status': 'error', 'message': 'Percentage required'})
    conn = get_db_connection()
    cursor = conn.cursor()
    factor = 1 + (percent / 100.0)
    if filter_text:
        cursor.execute("UPDATE Products SET basePrice = basePrice * %s WHERE name LIKE %s", (factor, f"%{filter_text}%"))
        count = cursor.rowcount
    else:
        cursor.execute("UPDATE Products SET basePrice = basePrice * %s", (factor,))
        count = cursor.rowcount
    conn.commit()
    conn.close()
    return jsonify({'status': 'success', 'count': count})

@app.route('/add_product', methods=['POST'])
def add_product():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO Products (internalSKU, name, basePrice) VALUES (%s, %s, %s)", (data['sku'], data['name'], data['price']))
        conn.commit()
        return jsonify({'status': 'success'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

@app.route('/import_products_csv', methods=['POST'])
def import_products_csv():
    file = request.files.get('file')
    if not file: return jsonify({'status': 'error', 'message': 'No file'})
    conn = get_db_connection()
    cursor = conn.cursor()
    added_count = 0
    try:
        stream = io.StringIO(file.stream.read().decode("UTF8", errors='ignore'), newline=None)
        csv_input = csv.DictReader(stream)
        for row in csv_input:
            sku = row.get('SKU') or row.get('sku') or row.get('Internal SKU')
            name = row.get('Description') or row.get('description') or row.get('Name')
            price = row.get('Price') or row.get('price') or row.get('Base Price')
            if sku and name and price:
                try:
                    cursor.execute("INSERT INTO Products (internalSKU, name, basePrice) VALUES (%s, %s, %s)", (sku, name, float(price)))
                    added_count += 1
                except: pass
        conn.commit()
        return jsonify({'status': 'success', 'count': added_count})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

# ==========================================
# 9. CUSTOMER MANAGER (Safe Mode)
# ==========================================
@app.route('/customers_manager', methods=['GET'])
def customers_manager():
    search = request.args.get('search', '')
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    sql = "SELECT * FROM Customers WHERE companyName LIKE %s OR priceGroupCode LIKE %s LIMIT 50"
    params = (f"%{search}%", f"%{search}%")
    cursor.execute(sql, params)
    customers = cursor.fetchall()
    conn.close()
    return jsonify(customers)

@app.route('/add_customer', methods=['POST'])
def add_customer():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        sql = """INSERT INTO Customers (
            priceGroupCode, companyName, contactName, email, phone, 
            addressLine1, city, state, zipCode, routeID, netCode, oldCode
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""
        vals = (
            data.get('priceGroupCode'), data.get('companyName'), data.get('contactName'), 
            data.get('email'), data.get('phone'), data.get('addressLine1'), data.get('city'), 
            data.get('state'), data.get('zipCode'), data.get('routeID'), data.get('netCode'), data.get('oldCode')
        )
        cursor.execute(sql, vals)
        conn.commit()
        return jsonify({'status': 'success'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

@app.route('/update_customer', methods=['POST'])
def update_customer():
    data = request.json
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        sql = """UPDATE Customers SET 
            priceGroupCode=%s, companyName=%s, contactName=%s, email=%s, 
            phone=%s, addressLine1=%s, city=%s, state=%s, zipCode=%s,
            routeID=%s, netCode=%s, oldCode=%s
            WHERE customerID=%s"""
        vals = (
            data.get('priceGroupCode'), data.get('companyName'), data.get('contactName'), 
            data.get('email'), data.get('phone'), data.get('addressLine1'), data.get('city'), 
            data.get('state'), data.get('zipCode'), data.get('routeID'), data.get('netCode'), data.get('oldCode'),
            data['customerID']
        )
        cursor.execute(sql, vals)
        conn.commit()
        return jsonify({'status': 'success'})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

# ✅ SAFE CUSTOMER IMPORT (Upsert Logic)
@app.route('/import_customers_csv', methods=['POST'])
def import_customers_csv():
    file = request.files.get('file')
    if not file: return jsonify({'status': 'error', 'message': 'No file'})
    conn = get_db_connection()
    cursor = conn.cursor()
    added_count = 0
    try:
        stream = io.StringIO(file.stream.read().decode("UTF8", errors='ignore'), newline=None)
        csv_input = csv.DictReader(stream)
        for row in csv_input:
            name = row.get('companyName') or row.get('Company') or row.get('Name') or row.get('companyName')
            cust_id = row.get('customerID') 
            
            if name and cust_id:
                try:
                    sql = """
                        INSERT INTO Customers (
                            customerID, priceGroupCode, companyName, contactName, email, phone, 
                            addressLine1, city, state, zipCode, routeID, netCode, oldCode
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON DUPLICATE KEY UPDATE
                            priceGroupCode=VALUES(priceGroupCode),
                            companyName=VALUES(companyName),
                            contactName=VALUES(contactName),
                            email=VALUES(email),
                            phone=VALUES(phone),
                            addressLine1=VALUES(addressLine1),
                            city=VALUES(city),
                            state=VALUES(state),
                            zipCode=VALUES(zipCode),
                            routeID=VALUES(routeID),
                            netCode=VALUES(netCode),
                            oldCode=VALUES(oldCode)
                    """
                    vals = (
                        cust_id,
                        row.get('priceGroupCode'), name, row.get('contactName'), row.get('email'), row.get('phone'), 
                        row.get('addressLine1'), row.get('city'), row.get('state'), row.get('zipCode'),
                        row.get('routeID'), row.get('netCode'), 
                        row.get('oldCode (Delete before import)') or row.get('oldCode')
                    )
                    cursor.execute(sql, vals)
                    added_count += 1
                except Exception as ex: print(f"Row Error: {ex}")
        conn.commit()
        return jsonify({'status': 'success', 'count': added_count})
    except Exception as e: return jsonify({'status': 'error', 'message': str(e)})
    finally: conn.close()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)