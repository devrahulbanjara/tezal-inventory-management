import json
import os
import shutil
import tempfile
import threading
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
PRODUCTS_FILE = os.path.join(DATA_DIR, "products.json")
ORDERS_FILE = os.path.join(DATA_DIR, "orders.json")
BACKUP_DIR = os.path.join(DATA_DIR, "backups")
BACKUP_KEEP_DAYS = 30

VALID_CHANNELS = {"Instagram", "WhatsApp", "Other"}

# Every read-modify-write of the JSON files happens while holding this lock so
# two requests can never interleave and lose each other's stock/order updates.
# Re-entrant so callers (e.g. main.create_order_action) can hold it across
# several storage calls.
LOCK = threading.RLock()


class StorageError(Exception):
    """Raised when a data file exists but cannot be parsed."""


def configure(data_dir):
    """Point storage at another data folder (used by tests)."""
    global DATA_DIR, PRODUCTS_FILE, ORDERS_FILE, BACKUP_DIR
    DATA_DIR = data_dir
    PRODUCTS_FILE = os.path.join(DATA_DIR, "products.json")
    ORDERS_FILE = os.path.join(DATA_DIR, "orders.json")
    BACKUP_DIR = os.path.join(DATA_DIR, "backups")

def _ensure_data_files():
    os.makedirs(DATA_DIR, exist_ok=True)
    
    if not os.path.exists(PRODUCTS_FILE):
        default_products = [
            {
                "id": 1,
                "code": "R-001",
                "name": "Ring 1 (Silver Floral)",
                "cost_price": 350.0,
                "selling_price": 650.0,
                "stock": 15,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            },
            {
                "id": 2,
                "code": "R-002",
                "name": "Ring 2 (Gold Minimalist)",
                "cost_price": 400.0,
                "selling_price": 750.0,
                "stock": 12,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            },
            {
                "id": 3,
                "code": "N-001",
                "name": "Butterfly Pendant Necklace",
                "cost_price": 550.0,
                "selling_price": 1100.0,
                "stock": 8,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            },
            {
                "id": 4,
                "code": "E-001",
                "name": "Pearl Drop Earrings",
                "cost_price": 250.0,
                "selling_price": 500.0,
                "stock": 20,
                "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
        ]
        _atomic_write(PRODUCTS_FILE, default_products)

    if not os.path.exists(ORDERS_FILE):
        _atomic_write(ORDERS_FILE, [])

def _read_json(filepath):
    _ensure_data_files()
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        # Never fall back to an empty list here: the next save would then
        # overwrite the whole file and silently wipe every product/order.
        raise StorageError(
            f"Could not read {filepath}: {exc}. Restore it from "
            f"{BACKUP_DIR} before using the app again."
        ) from exc
    if not isinstance(data, list):
        raise StorageError(f"{filepath} does not contain a JSON list.")
    return data

def _atomic_write(filepath, data):
    """Write to a temp file, fsync, then rename over the target.

    A crash or power cut mid-save leaves either the old file or the new one,
    never a half-written (corrupt) file.
    """
    directory = os.path.dirname(filepath)
    os.makedirs(directory, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, filepath)
    except BaseException:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise

def _daily_backup(filepath):
    """Keep one snapshot per file per day in data/backups/ (last 30 days)."""
    if not os.path.exists(filepath):
        return
    os.makedirs(BACKUP_DIR, exist_ok=True)
    stem = os.path.splitext(os.path.basename(filepath))[0]
    today = datetime.now().strftime("%Y-%m-%d")
    target = os.path.join(BACKUP_DIR, f"{stem}-{today}.json")
    if not os.path.exists(target):
        shutil.copy2(filepath, target)
        snapshots = sorted(
            f for f in os.listdir(BACKUP_DIR)
            if f.startswith(f"{stem}-") and f.endswith(".json")
        )
        for old in snapshots[:-BACKUP_KEEP_DAYS]:
            os.remove(os.path.join(BACKUP_DIR, old))

def _write_json(filepath, data):
    _ensure_data_files()
    _daily_backup(filepath)
    _atomic_write(filepath, data)

# ----------------- Products Management -----------------

def get_all_products(search=None):
    products = _read_json(PRODUCTS_FILE)
    if search:
        q = search.strip().lower()
        products = [p for p in products if q in p.get("code", "").lower() or q in p.get("name", "").lower()]
    products.sort(key=lambda x: x.get("code", ""))
    return products

def get_product_by_id(product_id):
    products = _read_json(PRODUCTS_FILE)
    for p in products:
        if p.get("id") == int(product_id):
            return p
    return None

def get_product_by_code(code):
    products = _read_json(PRODUCTS_FILE)
    c = code.strip().upper()
    for p in products:
        if p.get("code", "").upper() == c:
            return p
    return None

def add_product(code, name, cost_price, selling_price, stock):
    with LOCK:
        return _add_product(code, name, cost_price, selling_price, stock)

def _add_product(code, name, cost_price, selling_price, stock):
    clean_code = code.strip().upper()
    products = _read_json(PRODUCTS_FILE)
    if any(p.get("code", "").upper() == clean_code for p in products):
        return False, f"A product with code '{clean_code}' already exists."

    new_id = max([p.get("id", 0) for p in products], default=0) + 1
    new_prod = {
        "id": new_id,
        "code": clean_code,
        "name": name.strip(),
        "cost_price": float(cost_price),
        "selling_price": float(selling_price),
        "stock": int(stock),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    products.append(new_prod)
    _write_json(PRODUCTS_FILE, products)
    return True, f"Product {clean_code} added successfully."

def update_product(product_id, code, name, cost_price, selling_price, stock, expected_stock=None):
    """Update a product.

    ``expected_stock`` is the stock value the edit form was loaded with. If an
    order (or another tab) changed the stock since then, the save is rejected
    instead of silently overwriting that change.
    """
    with LOCK:
        return _update_product(product_id, code, name, cost_price, selling_price, stock, expected_stock)

def _update_product(product_id, code, name, cost_price, selling_price, stock, expected_stock):
    clean_code = code.strip().upper()
    pid = int(product_id)
    products = _read_json(PRODUCTS_FILE)
    
    for p in products:
        if p.get("id") != pid and p.get("code", "").upper() == clean_code:
            return False, f"Code '{clean_code}' is already used by another product."

    for p in products:
        if p.get("id") == pid:
            if expected_stock is not None and int(p.get("stock", 0)) != int(expected_stock):
                return False, (
                    f"Stock for {p.get('code')} changed to {p.get('stock')} while you were "
                    "editing (probably a new order or another tab). Review and save again."
                )
            p["code"] = clean_code
            p["name"] = name.strip()
            p["cost_price"] = float(cost_price)
            p["selling_price"] = float(selling_price)
            p["stock"] = int(stock)
            p["updated_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            _write_json(PRODUCTS_FILE, products)
            return True, f"Product {clean_code} updated successfully."
            
    return False, "Product not found."

def delete_product(product_id):
    with LOCK:
        return _delete_product(product_id)

def _delete_product(product_id):
    pid = int(product_id)
    products = _read_json(PRODUCTS_FILE)
    initial_len = len(products)
    products = [p for p in products if p.get("id") != pid]
    if len(products) < initial_len:
        _write_json(PRODUCTS_FILE, products)
        return True, "Product deleted."
    return False, "Product not found."

# ----------------- Orders & Billing Management -----------------

def generate_invoice_no():
    """Generates sequential invoice number for today: INV-YYYYMMDD-001"""
    today_str = datetime.now().strftime("%Y%m%d")
    orders = _read_json(ORDERS_FILE)
    prefix = f"INV-{today_str}-"
    # Use the highest number issued today, not the count: after an order is
    # deleted, counting would re-issue an existing invoice number and
    # overwrite that order's bill image.
    seq = 0
    for o in orders:
        inv = o.get("invoice_no", "")
        if inv.startswith(prefix) and inv[len(prefix):].isdigit():
            seq = max(seq, int(inv[len(prefix):]))
    return f"{prefix}{seq + 1:03d}"

def check_order_items(items):
    """Return an error message if the items cannot be fulfilled, else None.

    Every item must be an existing product and the total quantity per product
    (the same product may appear on several rows) must not exceed stock.
    """
    products = _read_json(PRODUCTS_FILE)
    prod_map = {p.get("code", "").upper(): p for p in products}
    wanted = {}
    for itm in items:
        code = itm["product_code"].strip().upper()
        qty = int(itm["quantity"])
        if qty < 1:
            return "Every item quantity must be at least 1."
        if code not in prod_map:
            return f"Product {code} is not in inventory."
        wanted[code] = wanted.get(code, 0) + qty
    for code, qty in wanted.items():
        available = int(prod_map[code].get("stock", 0))
        if qty > available:
            return f"Only {available} of {code} left in stock (order asks for {qty})."
    return None

def create_order(store_name, customer_name, customer_address, customer_phone, payment_method, notes, items, bill_image_path, channel="Other", delivery_charge=0.0, invoice_no=None):
    """Save an order and deduct stock.

    Raises ValueError if an item is unknown or stock is insufficient; nothing
    is written in that case.
    """
    with LOCK:
        error = check_order_items(items)
        if error:
            raise ValueError(error)
        return _create_order(store_name, customer_name, customer_address, customer_phone, payment_method, notes, items, bill_image_path, channel, delivery_charge, invoice_no)

def _create_order(store_name, customer_name, customer_address, customer_phone, payment_method, notes, items, bill_image_path, channel, delivery_charge, invoice_no):
    orders = _read_json(ORDERS_FILE)
    products = _read_json(PRODUCTS_FILE)

    invoice_no = invoice_no or generate_invoice_no()

    total_cost = 0.0
    total_selling = 0.0
    processed_items = []
    prod_map = {p.get("code", "").upper(): p for p in products}

    for itm in items:
        code = itm["product_code"].strip().upper()
        qty = int(itm["quantity"])
        cp = float(itm["cost_price"])
        sp = float(itm["selling_price"])
        subtot = round(sp * qty, 2)
        name = itm.get("product_name", "").strip() or (prod_map.get(code, {}).get("name", code))

        total_cost += cp * qty
        total_selling += subtot

        processed_items.append({
            "product_code": code,
            "product_name": name,
            "quantity": qty,
            "cost_price": cp,
            "selling_price": sp,
            "subtotal": subtot
        })

        if code in prod_map:
            prod_map[code]["stock"] = prod_map[code]["stock"] - qty

    total_profit = round(total_selling - total_cost, 2)
    delivery_charge = round(max(0.0, float(delivery_charge or 0)), 2)
    new_order_id = max([o.get("id", 0) for o in orders], default=0) + 1

    order_record = {
        "id": new_order_id,
        "invoice_no": invoice_no,
        "store_name": store_name,
        "channel": channel if channel in VALID_CHANNELS else "Other",
        "customer_name": customer_name.strip(),
        "customer_address": customer_address.strip(),
        "customer_phone": customer_phone.strip() if customer_phone else "",
        "payment_method": payment_method,
        "notes": notes.strip() if notes else "",
        "items": processed_items,
        "total_cost": round(total_cost, 2),
        "total_selling": round(total_selling, 2),
        "delivery_charge": delivery_charge,
        "grand_total": round(total_selling + delivery_charge, 2),
        "total_profit": total_profit,
        "bill_image_path": bill_image_path,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    orders.append(order_record)

    _write_json(ORDERS_FILE, orders)
    _write_json(PRODUCTS_FILE, products)

    return new_order_id, invoice_no

def get_order_by_id(order_id):
    oid = int(order_id)
    orders = _read_json(ORDERS_FILE)
    for o in orders:
        if o.get("id") == oid:
            return o
    return None

def get_all_orders(store_filter=None, date_filter=None, channel_filter=None):
    orders = _read_json(ORDERS_FILE)
    results = orders[:]
    if store_filter and store_filter.lower() != "all":
        results = [o for o in results if o.get("store_name", "").lower() == store_filter.lower()]

    if date_filter:
        results = [o for o in results if o.get("created_at", "").startswith(date_filter)]
    if channel_filter and channel_filter.lower() != "all":
        results = [o for o in results if o.get("channel", "Other").lower() == channel_filter.lower()]

    results.sort(key=lambda x: x.get("id", 0), reverse=True)
    return results

def delete_order(order_id):
    with LOCK:
        return _delete_order(order_id)

def _delete_order(order_id):
    oid = int(order_id)
    orders = _read_json(ORDERS_FILE)
    products = _read_json(PRODUCTS_FILE)
    prod_map = {p.get("code", "").upper(): p for p in products}

    target_order = None
    for o in orders:
        if o.get("id") == oid:
            target_order = o
            break

    if not target_order:
        return False

    for item in target_order.get("items", []):
        code = item.get("product_code", "").upper()
        qty = int(item.get("quantity", 0))
        if code in prod_map:
            prod_map[code]["stock"] += qty

    orders = [o for o in orders if o.get("id") != oid]

    _write_json(ORDERS_FILE, orders)
    _write_json(PRODUCTS_FILE, products)
    return True

def get_dashboard_stats():
    products = _read_json(PRODUCTS_FILE)
    orders = _read_json(ORDERS_FILE)

    total_products = len(products)
    total_orders = len(orders)
    total_revenue = sum(float(o.get("total_selling", 0.0)) for o in orders)
    total_cost = sum(float(o.get("total_cost", 0.0)) for o in orders)
    total_profit = sum(float(o.get("total_profit", 0.0)) for o in orders)

    today_str = datetime.now().strftime("%Y-%m-%d")
    today_orders_list = [o for o in orders if o.get("created_at", "").startswith(today_str)]
    today_orders = len(today_orders_list)
    today_revenue = sum(float(o.get("total_selling", 0.0)) for o in today_orders_list)
    today_profit = sum(float(o.get("total_profit", 0.0)) for o in today_orders_list)

    month_prefix = datetime.now().strftime("%Y-%m")
    month_orders_list = [o for o in orders if o.get("created_at", "").startswith(month_prefix)]
    month_orders = len(month_orders_list)
    month_revenue = sum(float(o.get("total_selling", 0.0)) for o in month_orders_list)
    month_profit = sum(float(o.get("total_profit", 0.0)) for o in month_orders_list)

    breakdown_map = {}
    channel_map = {}
    for o in orders:
        s_name = o.get("store_name", "Other")
        if s_name not in breakdown_map:
            breakdown_map[s_name] = [0, 0.0, 0.0]
        breakdown_map[s_name][0] += 1
        breakdown_map[s_name][1] += float(o.get("total_selling", 0.0))
        breakdown_map[s_name][2] += float(o.get("total_profit", 0.0))
        channel = o.get("channel", "Other")
        channel_map[channel] = channel_map.get(channel, 0) + 1

    store_breakdown = [
        (s, data[0], data[1], data[2]) for s, data in breakdown_map.items()
    ]
    channel_breakdown = [
        (channel, count) for channel, count in sorted(channel_map.items())
    ]

    return {
        "total_products": total_products,
        "total_orders": total_orders,
        "total_revenue": total_revenue,
        "total_cost": total_cost,
        "total_profit": total_profit,
        "today_orders": today_orders,
        "today_revenue": today_revenue,
        "today_profit": today_profit,
        "month_orders": month_orders,
        "month_revenue": month_revenue,
        "month_profit": month_profit,
        "store_breakdown": store_breakdown,
        "channel_breakdown": channel_breakdown,
        "low_stock_count": sum(1 for p in products if 0 < p.get("stock", 0) <= 3),
        "out_of_stock_count": sum(1 for p in products if p.get("stock", 0) <= 0)
    }
