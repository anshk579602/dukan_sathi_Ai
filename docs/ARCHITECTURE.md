# DukaanSathi AI — System Architecture & Technical Design

> **Tagline:** *"Bolkar hisaab, bina rukawat dukaan — One voice command. Multiple business updates. Zero unnecessary typing."*

---

## 1. High-Level Architectural Overview

DukaanSathi AI follows a layered client-server architecture separating conversational voice interaction, domain validation, financial persistence, and external document synchronization.

```mermaid
flowchart LR
    subgraph Frontend["React 18 + TypeScript SPA"]
        Mic["Web Speech API / Push-to-Talk"]
        VoicePanel["9-State Voice Assistant Panel"]
        ExcelUI["Live Excel Sheet Studio (/excel)"]
        Pages["Khata | Inventory | Ledger | Expenses"]
        AudioPlayer["Single-Voice MP3 Stream Player"]
    end

    subgraph Backend["FastAPI + SQLAlchemy 2.0 Backend"]
        AuthGuard["JWT + X-Shop-Id Isolation Guard"]
        NLP["Hindi/Hinglish/Devanagari NLP Engine"]
        LedgerSvc["Paise-Exact Transaction Service"]
        InvSvc["Milli-Unit Inventory Service"]
        ExcelSvc["6-Sheet OpenPyXL Auto-Sync Engine"]
        TtsPdfSvc["ElevenLabs / SwaraNeural TTS & PDF Builder"]
    end

    subgraph Storage["Data & Desktop Bridges"]
        DB[("SQLite / PostgreSQL\n12 Normalized Tables")]
        XLSX[("dukaansathi_store_data.xlsx\n(In-Place Sync + EXCEL.EXE)")]
        PDF[("DukaanSathi_Receipt_*.pdf\n(Clipboard + WhatsApp)")]
    end

    Mic --> VoicePanel
    VoicePanel --> AuthGuard
    ExcelUI --> AuthGuard
    Pages --> AuthGuard
    AuthGuard --> NLP
    AuthGuard --> LedgerSvc
    AuthGuard --> InvSvc
    AuthGuard --> ExcelSvc
    AuthGuard --> TtsPdfSvc
    LedgerSvc --> DB
    InvSvc --> DB
    LedgerSvc --> ExcelSvc
    InvSvc --> ExcelSvc
    ExcelSvc --> XLSX
    TtsPdfSvc --> PDF
    TtsPdfSvc --> AudioPlayer
```

---

## 2. 9-State Voice Assistant State Machine

The frontend Voice Copilot (`frontend/src/components/voice/VoiceAssistantPanel.tsx`) implements a deterministic 9-state lifecycle (`VoiceUIState` in `frontend/src/types/index.ts`):

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> listening: Tap Mic / Push-to-Talk
    listening --> transcribing: Speech Finalized / Audio Uploaded
    transcribing --> parsing: Transcript Captured
    parsing --> awaiting_clarification: Missing Amount or Customer
    awaiting_clarification --> parsing: User Speaks Clarification
    parsing --> awaiting_confirmation: Preview Mode Enabled
    awaiting_confirmation --> executing: User Clicks Confirm & Execute
    parsing --> executing: Direct Execution Mode Enabled
    executing --> success: Actions Committed + TTS MP3 Played
    parsing --> error: Network / Validation Failure
    executing --> error: Conflict / Balance Error
    success --> idle: Auto-Reset / Next Command
    error --> idle: Retry
```

---

## 3. Multi-Clause Hindi / Hinglish NLP Pipeline

Located in `backend/app/services/ai_voice_service.py`, the voice parser operates in 5 deterministic stages (with optional Gemini / OpenAI LLM augmentation when configured):

1. **Devanagari & Hinglish Normalization (`_transliterate_devanagari_keywords`)**:
   - Chrome's `hi-IN` speech recognition frequently outputs Devanagari script (`"रमेश के खाते में 250 रुपये चीनी और दाल के लिख दो"`).
   - The normalizer converts Hindi numerals (`०-९` -> `0-9`), maps Devanagari action keywords (`खाते`, `उधार`, `वापस`, `स्टॉक`, `कम`, `रसीद`, `व्हाट्सएप`, `एक्सेल`) to canonical Hinglish tokens, and phonetically transliterates remaining Devanagari words (e.g., `रमेश` -> `ramesh`, `अमन` -> `aman`) for fuzzy matching.
2. **Compound Clause Segmentation (`_split_into_clauses`)**:
   - Splits multi-action utterances on clause boundaries (`,`, `aur`, `and`, `phir`, `also`) while keeping conjunctions that join item names inside a single transaction (`"chini aur dal"`).
3. **Intent Classification**:
   - Classifies each clause into one of 16 `VoiceIntent` types:
     `credit_sale`, `repayment`, `cash_sale`, `stock_add`, `stock_update`, `low_stock_alert`, `add_customer`, `expense`, `query_udhaar`, `query_inventory`, `query_low_stock`, `query_daily_summary`, `send_whatsapp_receipt`, `open_excel_file`, `undo_last_transaction`, `switch_store_mode`, `navigate_page`.
4. **Fuzzy Entity Resolution**:
   - Matches customer names against `Customer.name` and product names against `Product.name` + comma-separated `Product.aliases` using substring and `SequenceMatcher` similarity thresholds.
5. **Zero-Hallucination Quantity Policy**:
   - If a shopkeeper says *"Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do"*, no item quantities were spoken. The parser records `items: [{name: "Chini", quantity: null}, {name: "Toor Dal", quantity: null}]` so the ledger records the items sold without guessing or deducting arbitrary stock quantities.

---

## 4. Financial & Inventory Accounting Invariants

### 4.1 Integer Paise Representation
All monetary values are stored in integer **paise** (`1 INR = 100 paise`):
- Conversion uses `Decimal(str(val)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` before multiplying by `100`.
- Prevents IEEE 754 floating-point drift across thousands of transactions.

### 4.2 Cash vs. Credit Separation
- **Credit Sales (`credit_sale`)**: Increase `Customer.current_balance_paise` and `Customer.total_credit_paise`. Count toward `Total Sales`, never toward `Cash Inflow`.
- **Repayments (`repayment`)**: Decrease `Customer.current_balance_paise` and increase `Customer.total_repaid_paise`. Validated against `current_balance_paise` so over-repayment is rejected unless `Shop.allow_overpayment` is `True`.
- **Reversals (`reversal`)**: Immutable compensating entry created via `POST /transactions/{id}/reverse` that restores `Customer.current_balance_paise` and restores any `StockMovement` deductions.

### 4.3 Milli-Unit Inventory & Unit Families
- Product stock is stored as `current_stock_milli` (`1 unit = 1000 milli-units`).
- Unit families:
  - **Mass**: `kg` (`1.0`), `gram` (`0.001`)
  - **Volume**: `litre` (`1.0`), `ml` (`0.001`)
  - **Count**: `piece`, `packet`, `dozen`
- Cross-family adjustments (e.g., deducting `litre` from a `kg` product) raise `HTTP 400 Bad Request`.

---

## 5. Live Excel & WhatsApp PDF Document Architecture

1. **In-Place 6-Sheet Workbook (`backend/app/services/excel_service.py`)**:
   - Every mutation (`create_transaction`, `reverse_transaction`, `create_product`, `adjust_product_stock`, `create_customer`, `create_expense`, `execute_voice`) invokes `sync_shop_to_excel_safe(db, shop)`.
   - Writes atomically via a temporary `.tmp.xlsx` file and replaces `~/Downloads/dukaansathi_store_data.xlsx` and `./dukaansathi_store_data.xlsx`.
2. **Official PDF Receipt & Clipboard Bridge (`backend/app/services/tts_and_pdf_service.py`)**:
   - Constructs a standalone PDF 1.4 binary stream (`DukaanSathi_Receipt_<Customer>.pdf`) with embedded Type1 Helvetica fonts, brand header banner, itemized summary table, and highlighted net Udhaar balance box.
   - Executes `Set-Clipboard -Path` on Windows so the PDF file itself is placed on the system clipboard while opening `https://api.whatsapp.com/send?phone=91...`.
