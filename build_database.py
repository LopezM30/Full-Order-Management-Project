import mysql.connector
import csv
import os
import sys

# --- CONFIGURATION ---
DB_CONFIG = {
    'host': 'db', # Use 'db' inside Docker, 'localhost' if testing locally
    'user': 'root',
    'password': 'Fishing+2026',
    'database': 'tackle_shop_v2'
}

def get_db_connection():
    try:
        return mysql.connector.connect(**DB_CONFIG)
    except:
        # Fallback for local testing
        DB_CONFIG['host'] = '127.0.0.1'
        return mysql.connector.connect(**DB_CONFIG)

def clean_sku(val):
    if not val: return ""
    # Remove BOM and whitespace, keep leading zeros
    return str(val).replace('\ufeff', '').strip()

def rebuild_database():
    print("\n⚠️  STARTING OPTIMIZED DATABASE REBUILD...")
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. DROP ALL TABLES (Clean Slate)
    print("🗑️  Dropping old tables...")
    # Disable foreign key checks to drop tables instantly
    cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
    tables = ['CustomerPricing', 'order_items', 'orders', 'invoices', 'Products', 'Customers']
    for t in tables:
        cursor.execute(f"DROP TABLE IF EXISTS {t}")
    cursor.execute("SET FOREIGN_KEY_CHECKS = 1")

    # 2. CREATE SCHEMA
    print("🏗️  Creating Table Structure...")
    
    cursor.execute("""
        CREATE TABLE Products (
            productID INT PRIMARY KEY,
            internalSKU VARCHAR(50),
            name VARCHAR(255),
            basePrice DECIMAL(10, 2),
            stockLevel INT DEFAULT 0,
            upc VARCHAR(50)
        )
    """)
    cursor.execute("CREATE INDEX idx_sku ON Products(internalSKU)")

    cursor.execute("""
        CREATE TABLE CustomerPricing (
            id INT AUTO_INCREMENT PRIMARY KEY,
            priceGroupCode VARCHAR(50),
            productID INT,
            LeadMastersSKU VARCHAR(50),
            customerSKU VARCHAR(50),
            customPrice DECIMAL(10, 2),
            FOREIGN KEY (productID) REFERENCES Products(productID)
        )
    """)

    cursor.execute("""
        CREATE TABLE Customers (
            customerID INT PRIMARY KEY,
            priceGroupCode VARCHAR(50),
            companyName VARCHAR(255),
            contactName VARCHAR(255),
            email VARCHAR(255),
            phone VARCHAR(50),
            addressLine1 VARCHAR(255),
            city VARCHAR(100),
            state VARCHAR(50),
            zipCode VARCHAR(20),
            routeID VARCHAR(50),
            netCode VARCHAR(50),
            oldCode VARCHAR(50)
        )
    """)

    # Orders & Invoices Tables
    cursor.execute("""
        CREATE TABLE orders (
            order_id INT AUTO_INCREMENT PRIMARY KEY,
            customer_name VARCHAR(255),
            ship_to_address TEXT,
            status VARCHAR(50),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE order_items (
            id INT AUTO_INCREMENT PRIMARY KEY,
            order_id INT,
            sku VARCHAR(50),
            quantity INT,
            unit_price DECIMAL(10,2),
            status VARCHAR(50),
            customer_sku TEXT,
            FOREIGN KEY (order_id) REFERENCES orders(order_id)
        )
    """)
    cursor.execute("""
        CREATE TABLE invoices (
            id INT AUTO_INCREMENT PRIMARY KEY,
            order_id INT,
            customer_name VARCHAR(255),
            ship_to_address TEXT,
            total_amount DECIMAL(10,2),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (order_id) REFERENCES orders(order_id)
        )
    """)

    # ---------------------------------------------------------
    # 6. IMPORT PRODUCTS (BATCH MODE)
    # ---------------------------------------------------------
    sku_to_id_map = {} # Maps '00110' -> 101
    
    if os.path.exists('products.csv'):
        print("📦 processing Products...")
        batch_products = []
        with open('products.csv', 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.DictReader(f)
            for row in reader:
                p_id = row.get('productID')
                sku = clean_sku(row.get('LeadMastersSKU'))
                name = row.get('Description')
                price = row.get('basePrice') or 0.00
                
                if p_id and sku:
                    # Prepare data for batch insert
                    batch_products.append((p_id, sku, name, price))
                    sku_to_id_map[sku] = p_id 

        # Bulk Insert
        if batch_products:
            print(f"   🚀 Bulk inserting {len(batch_products)} products...")
            cursor.executemany(
                "INSERT INTO Products (productID, internalSKU, name, basePrice) VALUES (%s, %s, %s, %s)",
                batch_products
            )
            conn.commit()
    else:
        print("❌ products.csv NOT FOUND!")

    # ---------------------------------------------------------
    # 7. IMPORT PRICING (BATCH MODE)
    # ---------------------------------------------------------
    pricing_file = 'Lead Masters Old SQL to New temp - Customer Pricing.csv'
    if not os.path.exists(pricing_file): pricing_file = 'pricing.csv'

    if os.path.exists(pricing_file):
        print(f"💲 Processing Pricing from {pricing_file}...")
        batch_pricing = []
        with open(pricing_file, 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.DictReader(f)
            for row in reader:
                group = row.get('priceGroupCode')
                sku = clean_sku(row.get('LeadMastersSKU'))
                cust_sku = clean_sku(row.get('customerSKU'))
                price = row.get('customPrice')

                # Find product ID from map
                prod_id = sku_to_id_map.get(sku)

                if prod_id:
                    batch_pricing.append((group, prod_id, sku, cust_sku, price))
        
        # Bulk Insert
        if batch_pricing:
            print(f"   🚀 Bulk inserting {len(batch_pricing)} pricing rules...")
            cursor.executemany("""
                INSERT INTO CustomerPricing 
                (priceGroupCode, productID, LeadMastersSKU, customerSKU, customPrice)
                VALUES (%s, %s, %s, %s, %s)
            """, batch_pricing)
            conn.commit()
    else:
        print("⚠️ No pricing CSV found.")

    # ---------------------------------------------------------
    # 8. IMPORT CUSTOMERS (BATCH MODE)
    # ---------------------------------------------------------
    if os.path.exists('customers.csv'):
        print("👤 Processing Customers...")
        batch_customers = []
        with open('customers.csv', 'r', encoding='utf-8', errors='ignore') as f:
            reader = csv.DictReader(f)
            for row in reader:
                old_c = row.get('oldCode (Delete before import)') or row.get('oldCode')
                batch_customers.append((
                    row.get('customerID'), row.get('priceGroupCode'), row.get('companyName'), 
                    row.get('contactName'), row.get('email'), row.get('phone'), 
                    row.get('addressLine1'), row.get('city'), row.get('state'), 
                    row.get('zipCode'), row.get('routeID'), row.get('netCode'), old_c
                ))
        
        if batch_customers:
            print(f"   🚀 Bulk inserting {len(batch_customers)} customers...")
            try:
                cursor.executemany("""
                    INSERT INTO Customers (
                        customerID, priceGroupCode, companyName, contactName, email, phone, 
                        addressLine1, city, state, zipCode, routeID, netCode, oldCode
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """, batch_customers)
                conn.commit()
            except Exception as e:
                print(f"   ⚠️ Customer Batch Error (likely duplicate ID): {e}")

    conn.close()
    print("\n✅ DATABASE REBUILD COMPLETE & OPTIMIZED!")

if __name__ == '__main__':
    rebuild_database()