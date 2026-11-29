# DukaanSathi AI — REST API Documentation

Base URL (Local Development): `http://127.0.0.1:8000`  
Interactive Swagger UI: `http://127.0.0.1:8000/docs`

---

## Authentication & Request Headers

All protected endpoints require:
```http
Authorization: Bearer <access_token>
X-Shop-Id: <active_shop_uuid>
Content-Type: application/json
```

---

## 1. Health & System Status

### `GET /health`
Returns server health and active environment.

**Response (`200 OK`):**
```json
{
  "status": "healthy",
  "service": "DukaanSathi AI",
  "environment": "development",
  "tagline": "Bolkar hisaab, bina rukawat dukaan."
}
```

---

## 2. Authentication & Multi-Shop Endpoints

### `POST /auth/register`
Registers a new shopkeeper user, creates their primary shop, and optionally seeds demo data.

**Request Body:**
```json
{
  "full_name": "Rajesh Sharma",
  "phone": "9876543210",
  "email": "rajesh@example.com",
  "password": "SecurePassword123",
  "shop_name": "Laxmi Kirana & General Store",
  "shop_category": "Kirana Store",
  "preferred_language": "hinglish",
  "seed_demo_data": true
}
```

### `POST /auth/login`
Authenticates with phone number or email.

**Request Body:**
```json
{
  "phone_or_email": "9876543210",
  "password": "SecurePassword123"
}
```

### `POST /shops/switch-mode`
Switches the active shop between realistic preset store modes (`"kirana"`, `"sabzi"`, `"cafe"`), resets demo data cleanly, and syncs the live Excel workbook.

**Request Body:**
```json
{
  "mode": "sabzi"
}
```

---

## 3. Voice Assistant & TTS Endpoints

### `POST /voice/parse`
Parses a Hindi, Hinglish, or English transcript into structured business actions without executing them yet.

**Request Body:**
```json
{
  "transcript": "Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai.",
  "language_hint": "hinglish"
}
```

**Response (`200 OK`):**
```json
{
  "voice_command_id": "c4f1c9a0-...",
  "raw_transcript": "Ramesh ke khaate mein 250 rupaye...",
  "normalized_transcript": "Ramesh ke khaate mein 250 rupaye...",
  "detected_language": "hinglish",
  "provider_used": "heuristic_multi_clause_v1",
  "overall_confidence": 0.92,
  "needs_clarification": false,
  "actions": [
    {
      "action_index": 0,
      "intent": "credit_sale",
      "customer_id": "...",
      "customer_name": "Ramesh",
      "amount": 250.0,
      "items": [
        { "name": "Chini (Sugar)", "quantity": null },
        { "name": "Toor Dal", "quantity": null }
      ],
      "requires_confirmation": true
    },
    {
      "action_index": 1,
      "intent": "repayment",
      "customer_id": "...",
      "customer_name": "Aman",
      "amount": 100.0,
      "requires_confirmation": true
    },
    {
      "action_index": 2,
      "intent": "low_stock_alert",
      "product_id": "...",
      "product_name": "Pyaj (Onion)",
      "requires_confirmation": false
    }
  ]
}
```

### `POST /voice/execute`
Atomically executes confirmed voice actions with idempotency protection (`409 Conflict` if the same `idempotency_key` is submitted twice).

### `POST /voice/direct`
Zero-click hands-free endpoint: parses, executes all ready actions, syncs the live Excel file, and returns a natural Hindi `voice_summary`.

### `POST /voice/tts-audio`
Synthesizes and returns an `audio/mpeg` MP3 stream spoken by **ElevenLabs Multilingual v2** (`eleven_multilingual_v2`) or **Microsoft Neural Hindi HD** (`hi-IN-SwaraNeural`).

**Request Body:**
```json
{
  "text": "Ji haan! Ramesh ke khaate mein 250 rupaye udhaar likh diya gaya hai."
}
```

---

## 4. Customers & Khata Ledger Endpoints

- `GET /customers?search=&only_due=false` — List customers sorted by outstanding Udhaar balance.
- `POST /customers` — Create a new customer profile with optional `opening_balance` and `credit_limit`.
- `PATCH /customers/{customer_id}` — Update customer details or credit limit.
- `GET /customers/{customer_id}/ledger` — Retrieve customer profile and chronological transaction ledger.

---

## 5. Transactions, Reversals & Expenses Endpoints

- `GET /transactions` — Filter transactions by `transaction_type`, `customer_id`, `start_date`, `end_date`.
- `POST /transactions` — Create a `cash_sale`, `credit_sale`, or `repayment` (supports `idempotency_key` and inventory `items[]`).
- `POST /transactions/{transaction_id}/reverse` — Create an immutable `reversal` entry restoring customer balance and stock.
- `GET /expenses` & `POST /expenses` — List or record shop operating expenses.

---

## 6. Inventory & Stock Adjustment Endpoints

- `GET /products` — List all products with calculated `is_low_stock` status.
- `POST /products` — Create a product with `unit` (`kg`, `gram`, `litre`, `ml`, `piece`, `packet`, `dozen`) and multilingual `aliases`.
- `POST /products/{product_id}/stock-adjustment` — Adjust stock (`add`, `subtract`, `set`, `flag_low_stock`) with unit family validation.
- `GET /inventory/low-stock` — List all products currently below threshold or manually flagged low stock.

---

## 7. Reports, Live Excel Studio & WhatsApp PDF Receipts

- `GET /reports/daily` — Returns daily metrics (`total_sales`, `cash_sales`, `credit_sales_udhaar`, `payments_collected`, `expenses_total`, `net_cash_inflow`, `total_outstanding_udhaar`, `low_stock_count`), recent transactions, and low-stock items.
- `GET /reports/excel-status` — Metadata and worksheet list for `dukaansathi_store_data.xlsx`.
- `GET /reports/excel-preview` — Full tabular JSON representation of all 6 worksheets for the `/excel` Web Studio.
- `PATCH /reports/excel-update-row` — Update a row inline from the Web Excel Studio and re-sync the `.xlsx` file.
- `POST /reports/open-excel` — Launch `dukaansathi_store_data.xlsx` directly in desktop Microsoft Excel (`EXCEL.EXE`).
- `GET /reports/export-excel` — Download the `.xlsx` workbook via browser.
- `POST /reports/receipt-pdf` — Generate an official PDF receipt (`mode: "download"` or `mode: "whatsapp_clipboard"`).
