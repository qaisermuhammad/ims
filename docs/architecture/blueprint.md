# Comprehensive Architecture & Technical Blueprint: Integrated E-Commerce Website & Inventory Management System (IMS) with Udhaar Ledger

This technical blueprint provides an exhaustive, production-grade architecture and implementation plan for deploying an integrated public e-commerce storefront and a backend Inventory Management, Sales, and Market Credit (*Udhaar*) Tracking System. It is engineered specifically for a retail/wholesale commodity business in Pakistan dealing with both fractional weight-based items (e.g., loose rice, pulses, sugar) and unit-based packaged goods.

---

## 1. System Architecture & Core Engine Design

A robust, data-consistent system requires an event-driven architecture where the frontend e-commerce portal and the physical point-of-sale (POS) function as channels feeding into a centralized database engine.

### Data Flow Diagram & System Boundary

```
+-----------------------------------------------------------------------+
|                           User Touchpoints                            |
|  +------------------------+             +--------------------------+  |
|  | Public Website (Web/PWA) |             |  In-Store Desktop POS    |  |
|  +-----------+------------+             +------------+-------------+  |
+--------------|---------------------------------------|----------------+
               | (HTTPS / JSON API)                    | (Local LAN / WebSocket)
               v                                       v
+-----------------------------------------------------------------------+
|                         API Gateway & Security                        |
|  - Rate Limiting & Firewalls (Cloudflare)                             |
|  - Authentication & AuthZ (JWT / OAuth2 / Session Tokens)             |
+--------------+---------------------------------------+----------------+
               |                                       |
               +-------------------+-------------------+
                                   |
                                   v
+-----------------------------------------------------------------------+
|                        Central Business Logic Engine                  |
|  +--------------------+  +--------------------+  +-----------------+  |
|  |  Inventory Engine  |  |  Accounts Ledger   |  |   Sales & CRM   |  |
|  |  (Fractional/Unit) |  |   (Udhaar/Khata)   |  |  (Wholesale/B2C)|  |
|  +--------+-----------+  +---------+----------+  +--------+--------+  |
+-----------|------------------------|----------------------|-----------+
            |                        |                      |
            +-------------------+----+----------------------+
                                |
                                v
+-----------------------------------------------------------------------+
|                            Database Layer                             |
|  - PostgreSQL (Primary Relational Store for Trans, Ledgers, Stocks)   |
|  - Redis (Session Cache, Live Inventory Stock Lock Pools)             |
+-----------------------------------------------------------------------+
```

### Module Breakdown
1. **Frontend Public Storefront:** Customer-facing responsive application for product browsing, current market rate checking, cart placement, order booking, and credit-limit requests.
2. **Backend Administration Dashboard:** Internal ERP panel visible only to management and sales staff, controlling stock adjustments, pricing tiers, customer profiles, debt tracking, and ledger audits.
3. **Core Inventory Engine:** A system capable of concurrent read-write locks to prevent duplicate stock commitment, designed specifically to calculate split measurements up to four decimal places for precise metric allocation.
4. **Double-Entry Bookkeeping Ledger:** Every transaction logs a balancing debit and credit entry, ensuring complete transparency for audit trails.

---

## 2. Exhaustive Database Schema Design (PostgreSQL)

To achieve absolute integrity regarding who bought stock, what inventory levels remain, and the real-time balance of market credit (*Udhaar*), the relational structure below is mandated.

```sql
-- Enums for Standardized System States
CREATE TYPE order_type_enum AS ENUM ('POS_Wholesale', 'POS_Retail', 'Web_Online');
CREATE TYPE order_status_enum AS ENUM ('Pending', 'Processing', 'Dispatched', 'Completed', 'Cancelled');
CREATE TYPE payment_status_enum AS ENUM ('Unpaid', 'Partially_Paid', 'Paid', 'Bad_Debt');
CREATE TYPE payment_method_enum AS ENUM ('Cash', 'Bank_Transfer', 'EasyPaisa', 'JazzCash', 'Market_Credit_Udhaar');
CREATE TYPE unit_of_measure_enum AS ENUM ('KG', 'Pack', 'Bottle', 'Bag_50KG', 'Bag_25KG');

-- 1. Inventory & Products Table
CREATE TABLE products (
    product_id BIGSERIAL PRIMARY KEY,
    sku VARCHAR(50) UNIQUE NOT NULL,
    product_name VARCHAR(255) NOT NULL,
    category VARCHAR(100) NOT NULL, -- e.g., 'Rice', 'Spices', 'Edible Oil'
    uom unit_of_measure_enum NOT NULL,
    current_stock NUMERIC(12, 4) NOT NULL DEFAULT 0.0000,
    safety_stock_threshold NUMERIC(12, 4) NOT NULL DEFAULT 10.0000,
    cost_price_per_uom NUMERIC(12, 2) NOT NULL,
    retail_price_per_uom NUMERIC(12, 2) NOT NULL,
    wholesale_price_per_uom NUMERIC(12, 2) NOT NULL,
    barcode VARCHAR(100) UNIQUE NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 2. Customer Profile & Credit Control (Udhaar) Table
CREATE TABLE customers (
    customer_id BIGSERIAL PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL,
    phone_number VARCHAR(20) UNIQUE NOT NULL, -- Core identifier in Pakistan
    cnic VARCHAR(15) UNIQUE NULL, -- Critical verification for large wholesale credit accounts
    business_name VARCHAR(255) NULL, -- For market wholesale buyers
    shipping_address TEXT NULL,
    credit_allowed BOOLEAN NOT NULL DEFAULT FALSE,
    max_credit_limit NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    current_outstanding_balance NUMERIC(12, 2) NOT NULL DEFAULT 0.00, -- Real-time dynamic Udhaar
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT chk_credit_balance CHECK (current_outstanding_balance <= max_credit_limit)
);

-- 3. Sales Orders Table
CREATE TABLE sales_orders (
    order_id BIGSERIAL PRIMARY KEY,
    invoice_number VARCHAR(100) UNIQUE NOT NULL, -- Formatted sequence: INV-YYYYMMDD-XXXXX
    customer_id BIGINT REFERENCES customers(customer_id) ON DELETE RESTRICT,
    order_type order_type_enum NOT NULL,
    order_status order_status_enum NOT NULL DEFAULT 'Pending',
    payment_status payment_status_enum NOT NULL DEFAULT 'Unpaid',
    total_amount NUMERIC(12, 2) NOT NULL,
    tax_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00, -- Multi-tiered FBR sales tax compliance if applicable
    discount_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    net_payable NUMERIC(12, 2) NOT NULL,
    amount_paid_upfront NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    amount_moved_to_udhaar NUMERIC(12, 2) NOT NULL DEFAULT 0.00,
    due_date DATE NULL, -- Date by which the Udhaar must be cleared
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- 4. Line Items Table (Handles fractional quantity splits for items like Rice)
CREATE TABLE order_items (
    order_item_id BIGSERIAL PRIMARY KEY,
    order_id BIGINT REFERENCES sales_orders(order_id) ON DELETE CASCADE,
    product_id BIGINT REFERENCES products(product_id) ON DELETE RESTRICT,
    ordered_quantity NUMERIC(12, 4) NOT NULL, -- e.g., 3.7550 KG of Basmati Rice
    unit_price_applied NUMERIC(12, 2) NOT NULL,
    total_item_cost NUMERIC(12, 2) NOT NULL
);

-- 5. Complete Financial Ledger & Udhaar Audit Trail
CREATE TABLE customer_ledger (
    ledger_entry_id BIGSERIAL PRIMARY KEY,
    customer_id BIGINT REFERENCES customers(customer_id) ON DELETE RESTRICT,
    order_id BIGINT REFERENCES sales_orders(order_id) ON DELETE SET NULL,
    entry_date TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    description TEXT NOT NULL, -- e.g., 'Debited via Invoice INV-20261104-001' or 'Cash recovery receipt REC-4091'
    debit_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00, -- Increases what the customer owes
    credit_amount NUMERIC(12, 2) NOT NULL DEFAULT 0.00, -- Decreases what the customer owes
    running_balance NUMERIC(12, 2) NOT NULL -- Snapshot of outstanding balance after entry execution
);

-- Indices for Maximum Query Performance
CREATE INDEX idx_products_sku_barcode ON products(sku, barcode);
CREATE INDEX idx_customers_phone ON customers(phone_number);
CREATE INDEX idx_sales_orders_invoice ON sales_orders(invoice_number);
CREATE INDEX idx_customer_ledger_customer ON customer_ledger(customer_id);
```

---

## 3. Advanced Stock Management Mechanics

### Handling Fractional vs. Unit Stock Metrics
1. **Unit Products:** Standard deduction loops. Quantities must always validate against integers when `uom` matches `Pack` or `Bottle`.
2. **Fractional Loose Goods (Rice, Sugar):** The system must accept inputs up to 4 decimal points. If bulk stock is purchased in 50KG woven polypropylene bags and sold by loose weight, the conversion algorithm must handle input/output metrics gracefully.

#### Wholesale Bag to Loose KG Fractional Conversion Formula:
$$	ext{Current Stock (KG)} = (	ext{Total Bags Received} 	imes 	ext{Bag Weight Constant}) - \sum 	ext{Retail Sales Quantities (KG)}$$

### Real-Time Concurrent Stock Allocation Pattern
To prevent "Ghost Stocking" (where a physical shopper and a digital online shopper purchase the exact same bag of remaining rice simultaneously), a Redis-backed row locking mechanism is implemented during cart checkout execution.

```python
import psycopg2
from redis import Redis
import time

redis_client = Redis(host='localhost', port=6379, db=0)

def process_checkout_stock_allocation(db_cursor, product_id, request_qty):
    lock_key = f"lock:product:{product_id}"
    # Attempt to acquire a distributed mutex lock valid for 5 seconds
    if redis_client.set(lock_key, "locked", ex=5, nx=True):
        try:
            # Execute database level isolation
            db_cursor.execute(
                "SELECT current_stock, product_name FROM products WHERE product_id = %s FOR UPDATE;",
                (product_id,)
            )
            product = db_cursor.fetchone()
            current_stock = product[0]

            if current_stock >= request_qty:
                new_stock = current_stock - request_qty
                db_cursor.execute(
                    "UPDATE products SET current_stock = %s WHERE product_id = %s;",
                    (new_stock, product_id)
                )
                return True, "Stock allocated successfully."
            else:
                return False, f"Insufficient stock for {product[1]}."
        finally:
            # Release lock explicitly
            redis_client.delete(lock_key)
    else:
        # Retry logic if lock is currently held by concurrent process
        time.sleep(0.2)
        return process_checkout_stock_allocation(db_cursor, product_id, request_qty)
```

---

## 4. Market Credit (Udhaar / Khata) Engine & Recovery Workflows

In Pakistani market structures (specifically wholesale commercial hubs like Akbari Mandi or local retail markets), trade credit is fundamental. Mismanaging this leads to instant bankruptcy via cash starvation. The workflow must lock down credit allocation systematically.

### Credit Check & Invoice Generation Pipeline
```
[Order Checkout Initialized]
             |
             v
{Is payment method marked as Udhaar/Market Credit?}
             |
             +---> NO  ---> Process standard transaction immediately.
             |
             +---> YES ---> Check Customer Profile: `credit_allowed == TRUE`?
                                 |
                                 +---> NO  ---> Abort transaction. Throw "Credit Blocked" alert.
                                 |
                                 +---> YES ---> Evaluate: `current_outstanding_balance + Net Payable <= max_credit_limit`?
                                                     |
                                                     +---> NO  ---> Abort transaction. Limit exceeded.
                                                     |
                                                     +---> YES ---> 1. Deduct Stock.
                                                                    2. Append to `sales_orders`.
                                                                    3. Update Customer Balance.
                                                                    4. Generate Credit Invoicing.
```

### Transaction Execution Trigger (Database Level Atomic Protection)
```sql
CREATE OR REPLACE FUNCTION execute_udhaar_transaction_audit()
RETURNS TRIGGER AS $$
BEGIN
    -- 1. Deduct the inventory quantity safely
    UPDATE products
    SET current_stock = current_stock - NEW.ordered_quantity
    WHERE product_id = NEW.product_id;

    -- Ensure stock hasn't dropped below zero accidentally
    IF (SELECT current_stock FROM products WHERE product_id = NEW.product_id) < 0 THEN
        RAISE EXCEPTION 'Inventory transaction aborted: Negative stock threshold crossed.';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
```

### Overdue Debt Recovery Escalation Hierarchy
The system automatically reviews the database ledger every morning at 08:00 PKT and acts on overdue `due_date` parameters using three integrated levels of communication:

1. **Phase 1: Automated SMS/WhatsApp Notification (Day 1 Past Due)**
   Sends a direct message via APIs like [Zong SMS Gateway](https://www.zong.com.pk/business/corporate-sms) or Twilio Business WhatsApp.
   *Template:* *"Dear [Business Name], an outstanding amount of RS [Balance] for Invoice [Invoice ID] is past its due date. Please clear payments via EasyPaisa or Bank Transfer to keep your credit line active."*
2. **Phase 2: Point-of-Sale Lockout (Day 7 Past Due)**
   Flag `credit_allowed` switches to `FALSE`. If the buyer walks into the store or attempts an online bulk checkout, the system automatically blocks the sale until a minimum payment threshold is logged.
3. **Phase 3: Legal Recovery Summary Compilation (Day 30 Past Due)**
   Compiles a complete system audit profile including timestamps, digital signatures of receipt, scanned CNIC details, and total signed invoices, ready to export as a litigation packet for regional commercial recovery experts.

---

## 5. Unified Frontend Public Website Framework

The public storefront acts as a primary tool for market reach, driving retail and wholesale sales leads directly into the system database.

### Core Web Components
*   **Dynamic Market Rate Ticker:** Essential for commodities like rice, where wholesale rates fluctuate based on crop cycles and export demands. Prices are pulled via API directly from the `products` table rows (`retail_price_per_uom` / `wholesale_price_per_uom`).
*   **Multi-Tier Customer Portal Login:**
    *   *Standard Retail Views:* Displays normal retail pricing per item/KG. Checkout paths display active digital wallets (EasyPaisa, JazzCash, Nayapay) or Cash on Delivery.
    *   *Verified Wholesaler Profile Views:* Requires CNIC verification during approval. Displays bulk price listings (e.g., pricing per 50KG Bag tier). Provides a request portal to upload payment verification checks or request *Udhaar* extensions.
*   **WhatsApp Core Checkout Route:** Given local trends, a one-click checkout option must be integrated to automatically format the digital cart into a clean text snippet and push it straight to the shop owner's business WhatsApp number.

---

## 6. Implementation, Setup & Tech Stack Deployment Blueprint

To deploy this architecture independently, follow this tech stack orchestration model:

### Recommended Technology Components
*   **Backend Application Server:** Python Ecosystem Framework using **FastAPI** (for lightning-fast API responses) or **Django REST Framework** (if out-of-the-box admin panels and robust user validation frameworks are desired).
*   **Frontend Engine:** **Next.js (React)** or Vue.js deployed as a Progressive Web Application (PWA). A PWA is vital because it can be installed on Android devices as a native application, running seamlessly over weak mobile data connections across local markets.
*   **Physical Shop Hardware Matrix:**
    *   *Scale Interface:* Connect a serial-to-USB RS232 standard digital scale. Use the POS browser interface to leverage the Web Serial API to pull reading flags directly from the scale automatically into the cart line items.
    *   *Receipt Printer:* Thermal integration via ESC/POS protocol commands sent directly to the local system print spooler.

### Hardware Interface Configuration Sample (Web Serial API for Scales)
```javascript
async function readWeightFromDigitalScale() {
  try {
    // Request permission to access the scale via serial USB port
    const port = await navigator.serial.requestPort();
    await port.open({ baudRate: 9600 });

    const textDecoder = new TextDecoderStream();
    const readableStreamClosed = port.readable.pipeTo(textDecoder.writable);
    const reader = textDecoder.readable.getReader();

    // Read the streaming scale weight strings continuously
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      if (value) {
        // Strip non-numeric artifacts sent by the weight micro-controller
        const validatedWeight = parseFloat(value.replace(/[^0-9.]/g, ''));
        document.getElementById('cart-weight-input').value = validatedWeight;
      }
    }
  } catch (error) {
    console.error("Scale Hardware Interface Connection Error: ", error);
  }
}
```

This extensive architectural design guarantees structural control, deep financial safety checks against irresponsible market credit allocation, precise decimal-point handling of physical commodities, and a modern customer acquisition engine via your digital web storefront.
