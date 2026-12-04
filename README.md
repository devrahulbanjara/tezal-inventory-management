# Tezal's inventory workspace
### Custom Built for **Mero Choice Nepal** & **Mero Wardrobe Nepal**

A clean, lightweight, and custom inventory management and digital billing web application built specifically for Tezal's business operations.

---

## 🌟 Highlights

- **Pure Simplicity**: Built with **FastAPI** and direct **JSON file storage** (`data/products.json` and `data/orders.json`). No SQLite, no database servers, and no unnecessary multi-threading.
- **Cross-Platform**: Runs seamlessly on **Windows, macOS, and Linux**.
  - Windows: Double-click [`run.bat`](run.bat) or run `python run.py`.
  - Mac / Linux: Run [`./run.sh`](run.sh) or `python3 run.py`.
- **Inline Field Validation**:
  - Errors appear directly under the field as Tezal fills the form — before anything is saved.
  - Checks required fields, valid prices, whole-number stock, duplicate product codes, valid phone/handle, and stock limits while adding order items.
- **Custom Product Codes**:
  - Add products with custom codes like `R-001` for Ring 1, `R-002` for Ring 2, `N-001` for Necklaces, etc.
  - Set Cost Price (purchase cost) and Selling Price (retail price).
  - Stock tracking with automatic deduction on orders.
  - Instant client-side search to filter products by code or name without page reloads.
- **Orders & digital bills**:
  - **Store Brand Selector**: Easily toggle between **Mero Choice Nepal** and **Mero Wardrobe Nepal**.
  - **Sales channel**: Instagram, WhatsApp, or Other.
  - **Customer Details**: Name, delivery address, and contact / handle.
  - **Product Picker Dropdown**: Searchable product selection with auto-filling prices and stock checks.
  - **Payment Methods**: Cash on Delivery (COD), eSewa, Khalti, Bank Transfer, Paid Online.
  - **Live Profit Calculator**: Real-time display of total cost, customer bill, and net profit before generating.
- **High-Resolution Bill Images**:
  - Automatically renders a digital bill as a **PNG image** ready to DM directly on Instagram, WhatsApp, or Viber.
  - **Date-Partitioned Organization**: Saved automatically in a date-wise structure:
    ```
    bill/
    └── 2026/
        └── 11/
            └── 05/
                ├── INV-20261105-001.png
                └── INV-20261105-002.png
    ```
- **Sales & Orders Dashboard**:
  - Total Revenue, Total Cost, and Total Net Profit tracking.
  - Monthly metrics: revenue, profit, order count, and stock attention.
  - Store and channel mix on the Dashboard.
  - Store performance breakdown (Mero Choice vs Mero Wardrobe).
  - Filter orders by store or date.
  - Restores stock if an order is cancelled or deleted.
- **Safe stock and order data**:
  - The server refuses an order that asks for more units than are in stock (rows for the same product are added up), so stock never goes negative.
  - If stock changed while a product's edit page was open (for example an order came in), saving is refused instead of overwriting the new stock.
  - Saves are atomic (write to a temp file, then rename), so a crash or power cut cannot leave a half-written JSON file.
  - The first save of each day copies the previous file to `data/backups/` (last 30 days kept). If a data file is ever unreadable the app stops with an error instead of starting empty; copy the latest good snapshot from `data/backups/` back over it.
- **Local only, no login**:
  - The server listens on `127.0.0.1` only and rejects requests whose `Host` is not `127.0.0.1` or `localhost` (blocks DNS-rebinding). To allow another host name, set `TEZAL_ALLOWED_HOSTS="name1,name2"`.
  - Form posts coming from another website (CSRF) are refused, so a page open in the same browser cannot delete orders or products.
  - There is no password: do not expose the port to a network.

---

## 🚀 How to Run (Mac, Windows, Linux)

### On Windows 🪟
You can simply **double-click** `run.bat` in File Explorer, or open Command Prompt / PowerShell:
```cmd
run.bat
```
*(Or run `python run.py`)*

### On Mac & Linux 🍎 🐧
Open Terminal in the project folder and run:
```bash
./run.sh
```
*(Or run `python3 run.py`)*

---

### Universal Python Command (Any OS)
If you prefer running with standard Python:
```bash
# 1. Activate venv
# On Windows: venv\Scripts\activate
# On Mac/Linux: source venv/bin/activate

# 2. Run
python main.py
```

Then open your web browser at:
👉 **`http://127.0.0.1:8000`**

---

## 🔒 Your data stays on this computer

`data/` (products and orders, including customer names, addresses and phone numbers) and `bill/` (bill images) are **not tracked by git** (see `.gitignore`). The app creates `data/products.json` and `data/orders.json` on first run.

- Never commit these folders: this repository is public.
- Back them up yourself, for example by copying `data/` and `bill/` to an external drive or a private cloud folder.

---

## 📁 Project Structure

```text
Tezal's Inventory Management/
├── main.py                 # FastAPI application routes and controllers
├── app.py                  # Standard launcher wrapper (python app.py)
├── run.py                  # Universal cross-platform launcher (Mac, Win, Linux)
├── run.sh                  # One-click startup script for macOS & Linux
├── run.bat                 # One-click startup batch script for Windows
├── storage.py              # Simple JSON data store (products.json, orders.json)
├── invoice_generator.py    # Cross-platform Pillow bill image generator
├── requirements.txt        # Plain requirements (fastapi, uvicorn, jinja2, Pillow)
├── test_app.py             # Automated end-to-end tests
├── test_storage.py         # Stock, order total and safe-save tests
├── test_security.py        # Host, cross-site post and bill path checks
├── conftest.py             # Runs tests against a temporary data folder
├── data/                   # Simple JSON data files (No complex database)
│   ├── products.json       # All inventory products
│   └── orders.json         # All customer orders and financial records
├── bill/                   # Date-partitioned bill images
│   └── YYYY/MM/DD/         # Everyday's bills stored in their own date folder
├── static/
│   ├── css/style.css       # Clean, modern, responsive styling
│   ├── js/order.js         # Dynamic line items & live profit calculation
│   └── js/validation.js    # Inline, real-time field validation
└── templates/
    ├── base.html           # Layout with navigation & flash alerts
    ├── dashboard.html      # Overview, stats, profit metrics & recent sales
    ├── inventory.html      # Product entry form & searchable table
    ├── edit_product.html   # Update product details & restock
    ├── new_order.html      # New order form with bill generator
    ├── bill_preview.html   # Digital bill image preview & download
    └── orders.html         # Order history & profit tracking
```

---

## 💡 How Tezal Uses It

1. **Add Inventory**: Go to **Products** (`/inventory`), type `R-001`, `Ring 1 (Floral)`, Cost `350`, Selling `650`, Stock `15`, and click Save.
2. **When a sale arrives**:
   - Click **New order** (`/orders/new`).
   - Select the shop and sales channel.
   - Pick the store: **Mero Choice Nepal** or **Mero Wardrobe Nepal**.
   - Type customer name & delivery address.
   - Pick `R-001` from the dropdown (selling and cost prices auto-populate).
   - See the real-time profit.
   - Click **Save order & generate bill**.
3. **Send to Customer**:
   - The digital invoice image appears immediately.
   - Click **⬇️ Download Bill Image (PNG)** and send it directly in the Instagram DM chat!

---

## 🧪 Development

Run the tests and the linter from the project folder (with the venv active):

```bash
pip install -r requirements.txt pytest ruff
pytest -q
ruff check .
```

GitHub Actions runs the same two commands on every push to `main` and every pull request (`.github/workflows/ci.yml`).
