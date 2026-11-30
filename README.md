# 🎙️ DukaanSathi AI — Voice-First Business Management Copilot for Indian Retailers

<div align="center">
  <img src="frontend/public/logo.svg" alt="DukaanSathi AI Logo" width="120" height="120" />
  <br />
  <img src="dukaansathi_logo.jpg" alt="DukaanSathi AI Banner" width="560" />

  <h3><b>"Bolkar hisaab, bina rukawat dukaan."</b></h3>
  <p><i>One voice command. Multiple business updates. Zero unnecessary typing.</i></p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" />
    <img src="https://img.shields.io/badge/FastAPI-0.115%2B-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
    <img src="https://img.shields.io/badge/React-18.3-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React 18" />
    <img src="https://img.shields.io/badge/TypeScript-5.6-3178C6?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript" />
    <img src="https://img.shields.io/badge/Tailwind_CSS-3.4-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white" alt="Tailwind CSS" />
    <img src="https://img.shields.io/badge/SQLAlchemy-2.0-D71F00?style=for-the-badge&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy 2.0" />
    <img src="https://img.shields.io/badge/ElevenLabs-Multilingual_v2-000000?style=for-the-badge" alt="ElevenLabs TTS" />
    <img src="https://img.shields.io/badge/License-MIT-166534?style=for-the-badge" alt="MIT License" />
  </p>
</div>

---

## 📑 Table of Contents

1. [Project Title](#-dukaansathi-ai--voice-first-business-management-copilot-for-indian-retailers)
2. [Project Logo & Banner](#-dukaansathi-ai--voice-first-business-management-copilot-for-indian-retailers)
3. [Professional Project Tagline](#3-professional-project-tagline)
4. [About the Project](#4-about-the-project)
5. [Problem Statement](#5-problem-statement)
6. [Our Solution](#6-our-solution)
7. [Key Features](#7-key-features)
8. [Detailed Feature Explanations](#8-detailed-feature-explanations)
9. [How the Project Works](#9-how-the-project-works)
10. [System Architecture](#10-system-architecture)
11. [Technology Stack](#11-technology-stack)
12. [Project Folder Structure](#12-project-folder-structure)
13. [Installation and Setup Instructions](#13-installation-and-setup-instructions)
14. [Prerequisites](#14-prerequisites)
15. [Environment Variables Configuration](#15-environment-variables-configuration)
16. [How to Run the Project Locally](#16-how-to-run-the-project-locally)
17. [API Documentation](#17-api-documentation)
18. [Database Structure](#18-database-structure)
19. [Screenshots & Live Demo Workflow](#19-screenshots--live-demo-workflow)
20. [Git Branch Strategy](#20-git-branch-strategy)
21. [Development Workflow](#21-development-workflow)
22. [Future Enhancements](#22-future-enhancements)
23. [Known Limitations](#23-known-limitations)
24. [Contributing Guidelines](#24-contributing-guidelines)
25. [License](#25-license)
26. [Contact and Author Information](#26-contact-and-author-information)

---

## 3. Professional Project Tagline

> **"Bolkar hisaab, bina rukawat dukaan — One voice command. Multiple business updates. Zero unnecessary typing."**

---

## 4. About the Project

**DukaanSathi AI** is a full-stack, voice-first business management copilot purpose-built for India's 12+ million neighborhood retailers—including **Kirana & General Stores**, **Sabzi & Fruit Vendors**, and **Small Tea/Snack Cafes**.

Instead of forcing busy shopkeepers to navigate complex forms or type on small screens while handling customers at the counter, DukaanSathi AI listens to natural **Hindi (Devanagari)**, **Hinglish**, and **English** voice commands. A single compound sentence can simultaneously record a customer credit sale (*Udhaar*), log a repayment (*Wasooli*), flag low inventory (*Stock Alert*), generate a formal **PDF Receipt Document** for WhatsApp, and synchronize a live multi-sheet **Microsoft Excel (`.xlsx`)** workbook in real time.

---

## 5. Problem Statement

Indian micro-retailers face critical operational bottlenecks with traditional point-of-sale (POS) and digital bookkeeping apps:

1. **Counter Rush vs. Manual Typing:** During peak hours, a shopkeeper weighing goods and handing out change cannot unlock a phone, search a customer list, type item names, and submit multiple forms.
2. **Forgotten Udhaar (Credit Leakage):** Because writing in paper *bahi-khata* registers or typing in apps is deferred until later, small credit entries (₹20–₹500) are frequently forgotten, directly eroding thin retail margins.
3. **Code-Mixed Speech Barriers:** Shopkeepers speak in natural code-mixed Hindi/Hinglish (*"Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne 100 wapas diye"*), which standard single-intent voice assistants fail to parse.
4. **Disconnected Spreadsheets & Receipts:** Shopkeepers want their familiar Excel sheets updated automatically and need a frictionless way to send verified PDF receipts to customers on WhatsApp without manual file selection.

---

## 6. Our Solution

**DukaanSathi AI** solves these challenges through an integrated, deterministic + AI-powered voice copilot:

- **Multi-Clause Voice Intelligence:** Decomposes a single spoken sentence into multiple independent, validated business actions (`credit_sale`, `repayment`, `cash_sale`, `stock_add`, `low_stock_alert`, `expense`, `send_whatsapp_receipt`, `open_excel_file`, `undo_last_transaction`, `switch_store_mode`, `navigate_page`).
- **Zero-Hallucination Accounting:** Never invents item quantities when none are spoken, uses integer **paise** (`1 INR = 100 paise`) to prevent floating-point rounding bugs, and strictly separates cash inflow from credit sales.
- **Single-Voice Neural Audio Feedback:** Speaks confirmations back in a single, natural Hindi/Hinglish voice powered by **ElevenLabs Multilingual v2** (`eleven_multilingual_v2`) with automatic fallback to **Microsoft Neural Hindi HD** (`hi-IN-SwaraNeural`).
- **In-Place Live Excel Sync & Web Studio:** Automatically updates `dukaansathi_store_data.xlsx` across 6 structured worksheets after every transaction, lets users edit cells inline in the browser, and launches desktop Microsoft Excel (`EXCEL.EXE`) in one click or voice command.
- **Automated WhatsApp PDF Receipt Bridge:** Generates branded PDF receipts, copies the PDF file directly to the system clipboard, and opens the customer's WhatsApp chat ready to paste (`Ctrl + V`).

---

## 7. Key Features

- 🎙️ **Multi-Action Hindi / Hinglish / English Voice Engine** (Devanagari + Roman phonetic matching)
- 🔊 **ElevenLabs Multilingual v2 & Neural Hindi HD Voice Feedback** (Single non-overlapping audio stream)
- 📒 **Paise-Exact Customer Udhaar (Credit) & Repayment Khata** with credit limit warnings
- 📦 **Milli-Unit Inventory Engine** (`kg`, `gram`, `litre`, `ml`, `piece`, `packet`, `dozen`) with automatic unit conversion
- 📊 **Live Excel Sheet Studio (`/excel`)** with 6 auto-synced worksheets, inline web row editing, and 1-click desktop `EXCEL.EXE` launch
- 📄 **Voice-Triggered WhatsApp PDF Receipt Generator** with automatic Windows Clipboard file attachment
- 🏪 **1-Tap Store Mode Switcher** (*Kirana Store*, *Sabzi Shop*, *Small Cafe*) with pre-seeded Indian retail datasets
- ↩️ **Immutable Audit Trail & Transaction Reversals** (Voice-enabled `"Pichhla transaction undo karo"`)
- 🔒 **Multi-Shop Isolation & Security** (PBKDF2-HMAC-SHA256, JWT Bearer tokens, `X-Shop-Id` guard, sliding-window rate limiter)

---

## 8. Detailed Feature Explanations

### 8.1 Multi-Clause Voice Parser & Exact Number Engine (`ai_voice_service.py` & `number_parser.py`)
- Splits compound Hindi/Hinglish utterances on natural conjunctions (*"aur"*, *"and"*, *"phir"*, commas) while preserving item lists (*"chini aur dal"*) and decimals (`75.5`).
- Preserves exact currency and quantity figures across spoken Hindi/Devanagari/Hinglish numerals (`250`, `230`, `145.5`, `"dhaai sau"`, `"sawa sau"`) via `number_parser.py`, including chunked 10-digit Indian mobile capture (`awaiting_customer_phone`) and missing-customer follow-ups (`awaiting_missing_customer`).
- Enforces strict balance direction: deduction/repayment phrasing (*"ghata"*, *"ghata do"*, *"ghatao"*, *"kam"*, *"kam kardo"*, *"kaat do"*, *"minus"*, *"deduct"*, *"wapas"*, *"jama"*) always resolves strictly to `repayment`, reducing pending Udhaar rather than adding.
- Performs Devanagari-to-Latin phonetic normalization and fuzzy matching (`SequenceMatcher`) against the active shop's customers and product aliases, plus multi-item bulk stock & dual-rate (`purchase_price` / `selling_price`) capture.
- Supports both **Direct Execution Mode** (`POST /voice/direct`) for instant hands-free operation and **Editable Preview Mode** (`POST /voice/parse` -> `POST /voice/execute`) with idempotency keys.

### 8.2 Financial & Inventory Precision (`transaction_service.py` & `inventory_service.py`)
- **Integer Paise Storage:** Every currency column (`amount_paise`, `current_balance_paise`, `total_credit_paise`, `total_repaid_paise`) is stored as a 64-bit integer in paise using `Decimal(..., ROUND_HALF_UP)`.
- **Cash vs. Credit Separation:**
  $$\text{Total Sales} = \text{Cash Sales} + \text{Credit Sales}$$
  $$\text{Net Cash Movement} = (\text{Cash Sales} + \text{Payments Collected}) - (\text{Expenses} + \text{Cash Purchases})$$
- **Unit Family Validation:** Selling `500 gram` of a product tracked in `kg` automatically deducts `0.5 kg` (`500 milli-units`). Attempting to deduct `litre` from a `kg` product is rejected with `HTTP 400`.

### 8.3 Live Excel Synchronization (`excel_service.py`)
- Maintains a formatted 6-sheet `.xlsx` workbook (`Daily_Summary`, `Customers_Khata`, `Transactions_Ledger`, `Inventory_Stock`, `Expenses`, `Voice_Commands_Log`).
- Updates the same file in-place in `~/Downloads/dukaansathi_store_data.xlsx` and the project root without creating duplicate files.
- Supports two-way inline row updates from the `/excel` web spreadsheet viewer via `PATCH /reports/excel-update-row`.

### 8.4 Official PDF Receipt & Automatic WhatsApp Clipboard Bridge (`whatsapp_receipt_service.py` & `tts_and_pdf_service.py`)
- Generates a valid PDF 1.4 document (`DukaanSathi_Receipt_<Customer>.pdf`) showing shop details, receipt ID, transaction breakdown, historical credit/repaid totals, and net outstanding Udhaar balance.
- Synchronously copies the physical PDF file onto the Windows Clipboard (`CF_HDROP` via Win32 `ctypes` with PowerShell `-STA` fallback), triggers automatic browser download + Web Share API attachment support, and opens WhatsApp chat ready to attach (`Ctrl + V`).

---

## 9. How the Project Works

```mermaid
sequenceDiagram
    actor Shopkeeper
    participant UI as React Voice Copilot
    participant API as FastAPI Backend
    participant NLP as Hindi/Hinglish Voice Engine
    participant DB as SQLAlchemy (SQLite/PostgreSQL)
    participant Excel as Live Excel (.xlsx) & PDF Engine
    participant TTS as ElevenLabs / Neural HD TTS

    Shopkeeper->>UI: Speaks command in Hindi / Hinglish
    UI->>API: POST /voice/direct (or /voice/parse + /voice/execute)
    API->>NLP: Segment clauses, transliterate Devanagari & match entities
    NLP-->>API: Validated Structured Actions[]
    API->>DB: Execute atomic ledger, stock, or reversal updates
    API->>Excel: Sync 6-sheet dukaansathi_store_data.xlsx in-place
    API-->>UI: ExecutedActionResult[] + Hindi voice_summary
    UI->>API: POST /voice/tts-audio (voice_summary)
    API->>TTS: Synthesize MP3 (ElevenLabs Multilingual v2 / SwaraNeural)
    TTS-->>UI: Stream single-voice MP3 confirmation
    UI-->>Shopkeeper: Plays clear Hindi audio & refreshes live UI cards
```

---

## 10. System Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend SPA (React 18 + TypeScript + Vite + Tailwind CSS)"]
        VoiceUI["9-State Voice Copilot & Push-to-Talk Bar"]
        Pages["Dedicated Views: Khata | Inventory | Ledger | Excel Studio | Expenses | Settings"]
        WebSpeech["Web Speech API (hi-IN / en-IN) + Single Audio Player"]
    end

    subgraph Server["Backend API (FastAPI + Pydantic v2 + SQLAlchemy 2.0)"]
        Security["Security Layer: JWT Bearer + X-Shop-Id Guard + Rate Limiter"]
        Routers["REST Routers: /auth | /customers | /transactions | /products | /voice | /reports"]
        Services["Domain Services: AI Voice NLP | Transaction Ledger | Inventory | Excel Sync | TTS & PDF"]
    end

    subgraph Storage["Persistence & External Integrations"]
        Database[("SQLite (Local) / PostgreSQL (Prod)\n12 Normalized Tables")]
        ExcelFile[("Live Excel Workbook\ndukaansathi_store_data.xlsx")]
        PDFReceipt[("Official PDF Receipts\nDukaanSathi_Receipt_*.pdf")]
        VoiceCloud["ElevenLabs Multilingual v2 /\nMicrosoft Neural Hindi HD"]
    end

    VoiceUI --> WebSpeech
    VoiceUI --> Security
    Pages --> Security
    Security --> Routers
    Routers --> Services
    Services --> Database
    Services --> ExcelFile
    Services --> PDFReceipt
    Services --> VoiceCloud
```

For a deep dive into internal design patterns and state machines, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## 11. Technology Stack

| Layer | Technologies Used |
| :--- | :--- |
| **Frontend** | React 18.3, TypeScript 5.6, Vite 5.4, Tailwind CSS 3.4, TanStack React Query v5, React Router v6, React Hook Form, Zod, Axios, Lucide Icons |
| **Backend** | Python 3.11+, FastAPI 0.115+, Uvicorn, SQLAlchemy 2.0, Alembic 1.13, Pydantic v2, PyJWT, HTTPX |
| **Voice & AI** | Web Speech API (`hi-IN`), Deterministic Hindi/Hinglish/Devanagari NLP Parser, Optional Gemini 2.5 Flash / OpenAI GPT-4o-mini, ElevenLabs Multilingual v2 (`eleven_multilingual_v2`), Edge-TTS (`hi-IN-SwaraNeural`) |
| **Spreadsheets & Docs** | OpenPyXL 3.1.5 (Multi-sheet `.xlsx` generation & in-place sync), Native PDF 1.4 Receipt Builder |
| **Database** | SQLite 3 (Local Zero-Config Development), PostgreSQL 15+ (Production via Render Blueprint) |
| **Testing** | Pytest + FastAPI TestClient (Backend), Vitest + React Testing Library + JSDOM (Frontend) |

---

## 12. Project Folder Structure

```text
shopkeeper_helper/
├── .env.example                       # Environment variables template (Backend + Frontend)
├── .gitignore                         # Ignores virtualenvs, node_modules, caches, DBs & secrets
├── CHANGELOG.md                       # Release history and version notes
├── CODE_OF_CONDUCT.md                 # Contributor Covenant Code of Conduct
├── CONTRIBUTING.md                    # Fork, branch, test, and pull request guidelines
├── LICENSE                            # MIT License
├── README.md                          # Comprehensive project documentation
├── SECURITY.md                        # Security policy and vulnerability reporting
├── dukaansathi_logo.jpg               # Project brand banner image
├── package.json                       # Root workspace scripts (dev, start, build, test)
├── render.yaml                        # Render cloud deployment blueprint (API + Static + Postgres)
├── run-app.mjs                        # Cross-platform full-stack launcher (FastAPI + Vite)
├── start-all.ps1                      # Windows PowerShell full-stack launcher
├── start-backend.bat                  # Windows batch launcher for FastAPI backend
├── start-frontend.bat                 # Windows batch launcher for Vite frontend
├── docs/
│   ├── API_DOCUMENTATION.md           # Full REST endpoint reference with payloads
│   ├── ARCHITECTURE.md                # System design, accounting rules & voice state machine
│   └── BRANCH_STRATEGY.md             # Git branching model and workflow guide
├── backend/
│   ├── alembic.ini                    # Alembic migration configuration
│   ├── package.json                   # Convenience launcher script from backend directory
│   ├── pyproject.toml                 # Python package metadata and dependencies
│   ├── alembic/
│   │   ├── env.py                     # Alembic migration environment runner
│   │   ├── script.py.mako             # Migration template
│   │   └── versions/
│   │       └── 001_initial_schema.py  # Initial 12-table normalized database schema
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py                  # Pydantic BaseSettings environment configuration
│   │   ├── database.py                # SQLAlchemy 2.0 engine and session dependency
│   │   ├── main.py                    # FastAPI app initialization, CORS & health check
│   │   ├── models.py                  # 12 SQLAlchemy ORM models with shop_id indexing
│   │   ├── schemas.py                 # Pydantic v2 schemas & paise/milli-unit converters
│   │   ├── security.py                # PBKDF2 hashing, JWT auth, shop guard & rate limiter
│   │   ├── routers/
│   │   │   ├── auth.py                # Registration, login, demo seed & store-mode switcher
│   │   │   ├── customers.py           # Customer CRUD & customer-specific khata ledger
│   │   │   ├── inventory.py           # Product CRUD, stock adjustments & low-stock alerts
│   │   │   ├── reports.py             # Daily summary, live Excel sync/edit & PDF receipts
│   │   │   ├── transactions.py        # Cash/credit sales, repayments, reversals & expenses
│   │   │   └── voice.py               # Voice transcribe, parse, execute, direct & TTS MP3
│   │   └── services/
│   │       ├── ai_voice_service.py        # Multi-clause Hindi/Hinglish/Devanagari NLP parser & multi-turn flows
│   │       ├── excel_service.py           # 6-sheet Excel builder, inline editor & EXCEL.EXE launcher
│   │       ├── inventory_service.py       # Unit family conversion, dual-rate & stock movement service
│   │       ├── number_parser.py           # Exact Hindi/Devanagari/Hinglish number & 10-digit mobile parser
│   │       ├── reporting_service.py       # Cash vs. credit financial reporting engine
│   │       ├── transaction_service.py     # Paise-exact ledger accounting & reversal service
│   │       ├── tts_and_pdf_service.py     # ElevenLabs/Neural TTS, PDF receipt builder & Win32 CF_HDROP bridge
│   │       └── whatsapp_receipt_service.py# Automatic khata receipt workflow & attachment metadata builder
│   └── tests/
│       ├── test_api.py                    # End-to-end Pytest suite for auth, khata, stock & voice
│       └── test_upgrades.py               # Regression suite for exact numbers, deductions & WhatsApp PDF
└── frontend/
    ├── index.html                         # HTML entry point
    ├── package.json                       # Frontend dependencies and scripts
    ├── postcss.config.js                  # PostCSS configuration
    ├── tailwind.config.js                 # Custom retail theme palette (Forest Green & Amber Gold)
    ├── tsconfig.json                      # TypeScript compiler configuration
    ├── vite.config.ts                     # Vite bundler & Vitest test runner configuration
    ├── public/
    │   ├── dukaansathi_logo.jpg           # Static brand icon
    │   └── logo.svg                       # Animated SVG brand logo with sonic waves
    └── src/
        ├── App.tsx                        # Route definitions and ProtectedShell wrapper
        ├── index.css                      # Tailwind directives & custom scrollbars
        ├── main.tsx                       # React DOM root mounting
        ├── components/
        │   ├── excel/
        │   │   └── LiveExcelViewer.tsx    # Interactive multi-sheet web spreadsheet editor
        │   ├── layout/
        │   │   └── AppLayout.tsx          # Sidebar, store switcher, daily strip & floating mic
        │   ├── ui/
        │   │   ├── CommonUI.tsx           # BrandLogo, MetricCard, Modal, ConfirmDialog, Badges
        │   │   └── IntroSplash.tsx        # Animated splash screen intro on launch
        │   └── voice/
        │       ├── DynamicVoiceGuide.tsx  # Shop-aware voice command examples panel
        │       └── VoiceAssistantPanel.tsx# 9-state Voice Copilot & ElevenLabs audio player
        ├── context/
        │   ├── AuthContext.tsx            # User session, active shop & demo mode provider
        │   └── ToastContext.tsx           # Non-blocking toast notification & top alert provider
        ├── pages/
        │   ├── AuthPage.tsx               # Login, registration & 1-Click Live Demo entry
        │   ├── CustomersPage.tsx          # Customer Khata directory & WhatsApp PDF modal
        │   ├── DashboardPage.tsx          # Store overview dashboard
        │   ├── ExcelManagerPage.tsx       # Dedicated Live Excel Sheet Studio (/excel)
        │   ├── ExpensesPage.tsx           # Shop expenses tracker (/expenses)
        │   ├── InventoryPage.tsx          # Inventory manager with 1-tap restock (/inventory)
        │   ├── ReportsAndSettingsPages.tsx# Business analytics & store configuration (/settings)
        │   ├── TransactionsPage.tsx       # Full transaction log with reversals
        │   ├── UdhaarLedgerPage.tsx       # Udhaar & Wasooli ledger (/ledger)
        │   └── VoiceAssistantPage.tsx     # Primary Voice Copilot home screen (/)
        ├── services/
        │   └── api.ts                     # Typed Axios client, auth interceptors & WhatsApp receipt helper
        ├── test/
        │   ├── App.test.tsx               # Vitest component, exact numbers & WhatsApp flow tests
        │   └── setup.ts                   # Testing Library & JSDOM setup
        ├── types/
        │   └── index.ts                   # TypeScript domain models & Voice UI state types
        └── utils/
            ├── numberParser.ts            # Exact client number formatting & live phone digit extractor
            └── shopVoiceSuggestions.ts    # Context-aware shop voice chips & guide builder
```

---

## 13. Installation and Setup Instructions

### 14. Prerequisites

- **Python**: `3.11` or higher (supports standard `venv` or `uv`)
- **Node.js**: `18.0` or higher with `npm`
- **Git**: `2.30+`
- **Browser**: Google Chrome or Microsoft Edge (recommended for Web Speech API `hi-IN` voice recognition)

### Step-by-Step Installation

1. **Clone the Repository**
   ```bash
   git clone https://github.com/anshk579602/dukan_sathi_Ai.git
   cd dukan_sathi_Ai
   ```

2. **Set Up the Python Backend Virtual Environment**
   ```bash
   cd backend
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   # macOS / Linux:
   # ./venv/bin/pip install -e ".[dev]"
   cd ..
   ```

3. **Install Frontend Dependencies**
   ```bash
   cd frontend
   npm install
   cd ..
   ```

---

## 15. Environment Variables Configuration

Copy the root `.env.example` file to `backend/.env` (and `frontend/.env` if customizing the API URL):

```bash
cp .env.example backend/.env
```

| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `APP_NAME` | `"DukaanSathi AI"` | Application display name |
| `ENVIRONMENT` | `"development"` | Runtime environment (`development`, `test`, `production`) |
| `SECRET_KEY` | *(dev placeholder)* | 64-character secret key used for signing JWT Bearer tokens |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | JWT token validity duration in minutes (24 hours) |
| `DATABASE_URL` | `"sqlite:///./dukaansathi.db"` | SQLAlchemy connection string (SQLite locally, PostgreSQL in prod) |
| `CORS_ORIGINS` | `"http://localhost:5173,..."` | Comma-separated allowed frontend origins |
| `AI_PROVIDER` | `"auto"` | Voice NLP parser mode (`auto`, `gemini`, `openai`, `heuristic`) |
| `GEMINI_API_KEY` | `""` | Optional Google Gemini API key for LLM fallback |
| `OPENAI_API_KEY` | `""` | Optional OpenAI API key for Whisper / GPT-4o-mini |
| `ELEVENLABS_API_KEY` | `""` | Optional ElevenLabs API key for `eleven_multilingual_v2` voice output |
| `ELEVENLABS_VOICE_ID` | `"21m00Tcm4TlvDq8ikWAM"` | ElevenLabs Voice ID (configurable at runtime via UI modal) |
| `NEURAL_TTS_VOICE` | `"hi-IN-SwaraNeural"` | Default Microsoft Neural Hindi HD voice when ElevenLabs key is blank |
| `ALLOW_OVERPAYMENT` | `false` | Disallows customer repayments exceeding their due Udhaar balance |
| `VITE_API_BASE_URL` | `"http://localhost:8000"` | Backend API base URL consumed by the React frontend |

---

## 16. How to Run the Project Locally

### Option A — Unified Single-Command Launcher (Recommended)
From the repository root, start both the **FastAPI Backend (`127.0.0.1:8000`)** and **Vite Frontend (`localhost:5173`)** together:

```bash
npm run dev
# Or directly via Node:
node run-app.mjs
```

### Option B — Start Backend and Frontend in Separate Terminals

**Terminal 1 (Backend API):**
```bash
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 (Frontend Web App):**
```bash
cd frontend
npm run vite
```

- **Web Application:** `http://localhost:5173`
- **Interactive Swagger / OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Health Check Endpoint:** `http://127.0.0.1:8000/health`

### Running Automated Tests & Production Build

```bash
# 1. Run Backend Unit & Upgrade Regression Suite
.\backend\.venv\Scripts\python.exe -m unittest backend/tests/test_upgrades.py -v

# Or full Pytest suite (when pytest is installed)
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -v

# 2. Run Frontend Vitest Suite
npm test

# 3. Verify TypeScript & Production Bundle Build
npm run build
```

---

## 17. API Documentation

DukaanSathi AI exposes a RESTful JSON API organized into 6 modules. Full request/response schemas are documented in [`docs/API_DOCUMENTATION.md`](docs/API_DOCUMENTATION.md).

| Module | Endpoint | Method | Description |
| :--- | :--- | :--- | :--- |
| **Health** | `/health` | `GET` | Service health status and environment check |
| **Auth & Shops** | `/auth/register` | `POST` | Register shopkeeper account and create initial shop |
| **Auth & Shops** | `/auth/login` | `POST` | Authenticate via phone/email and receive JWT token |
| **Auth & Shops** | `/shops/seed-demo` | `POST` | Seed Hackathon Kirana demo data & sync Excel file |
| **Auth & Shops** | `/shops/switch-mode` | `POST` | Switch between `kirana`, `sabzi`, and `cafe` datasets |
| **Voice Copilot** | `/voice/parse` | `POST` | Parse Hindi/Hinglish speech into structured actions |
| **Voice Copilot** | `/voice/execute` | `POST` | Execute confirmed actions with idempotency protection |
| **Voice Copilot** | `/voice/direct` | `POST` | Zero-click parse + execute + Hindi voice response |
| **Voice Copilot** | `/voice/tts-audio` | `POST` | Stream single-voice MP3 (ElevenLabs / Neural Hindi HD) |
| **Customers** | `/customers` | `GET / POST` | List, search, or create customer khata profiles |
| **Customers** | `/customers/{id}/ledger` | `GET` | Retrieve chronological customer Udhaar & repayment ledger |
| **Transactions** | `/transactions` | `GET / POST` | Record cash sale, credit sale (udhaar), or repayment |
| **Transactions** | `/transactions/{id}/reverse` | `POST` | Immutable reversal restoring customer balance & stock |
| **Inventory** | `/products` | `GET / POST` | List or add products with unit and alias support |
| **Inventory** | `/products/{id}/stock-adjustment` | `POST` | Add, subtract, or set stock with unit conversion |
| **Reports & Excel** | `/reports/daily` | `GET` | Daily cash sales, credit sales, collections & net cash |
| **Reports & Excel** | `/reports/excel-preview` | `GET` | Read all 6 live Excel worksheets as JSON for Web Studio |
| **Reports & Excel** | `/reports/excel-update-row` | `PATCH` | Inline edit a customer/product/expense row & sync `.xlsx` |
| **Reports & Excel** | `/reports/open-excel` | `POST` | Open live `dukaansathi_store_data.xlsx` in `EXCEL.EXE` |
| **Reports & Excel** | `/reports/receipt-pdf` | `POST` | Generate PDF receipt, copy to clipboard & open WhatsApp |

---

## 18. Database Structure

The database schema (`backend/app/models.py`) consists of **12 normalized tables**, every domain record scoped by `shop_id` with foreign key constraints and composite indexes:

1. `users` — Shopkeeper accounts, hashed passwords, and preferred language (`hi-IN`, `hinglish`, `en-IN`).
2. `shops` — Store metadata, category (`Kirana Store`, `Sabzi Shop`, `Small Cafe`), currency, and overpayment policy.
3. `shop_members` — Role-based association (`owner`, `staff`) enforcing multi-tenant isolation.
4. `customers` — Customer profiles and integer paise ledger balances (`current_balance_paise`, `total_credit_paise`, `total_repaid_paise`, `credit_limit_paise`).
5. `products` — Inventory catalog with `aliases`, `unit`, `current_stock_milli`, `min_stock_threshold_milli`, and `manual_low_stock_flag`.
6. `transactions` — Immutable financial ledger entries (`cash_sale`, `credit_sale`, `repayment`, `expense`, `reversal`) with `idempotency_key` and `reversed_by_id`.
7. `transaction_items` — Line-item quantities (`quantity_milli`) and prices linked to transactions.
8. `repayments` — Dedicated repayment audit records tracking `balance_before_paise` and `balance_after_paise`.
9. `expenses` — Daily shop operating expenses (`Rent`, `Electricity`, `Transport`, `Packaging`, `Supplies`).
10. `stock_movements` — Complete inventory audit trail (`sale`, `restock`, `manual_adjustment`, `reversal_restore`).
11. `voice_command_logs` — Raw transcripts, detected language, parsed JSON actions, confidence scores, and execution status.
12. `daily_summaries` — Pre-aggregated daily snapshots of cash sales, credit sales, collections, and expenses.

---

## 19. Screenshots & Live Demo Workflow

### 1-Click Live Demo Walkthrough
1. Launch the app at `http://localhost:5173` and click **"1-Click Live Demo"** on the login page (or use the top store switcher to toggle between **Kirana Store**, **Sabzi Shop**, and **Small Cafe**).
2. On the **Voice Copilot (`/`)** screen, tap the microphone (or click a voice preset chip) and speak:
   - *"Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do, Aman ne aaj 100 rupaye udhaar wapas diye, aur pyaj ka stock kam hai."*
   - *"Ramesh ko WhatsApp par receipt bhejo"* — Generates `DukaanSathi_Receipt_Ramesh.pdf`, copies the PDF file to your clipboard, and opens WhatsApp.
   - *"Excel file kholo"* — Launches `dukaansathi_store_data.xlsx` directly in desktop Microsoft Excel.
   - *"Pichhla transaction undo karo"* — Reverses the latest entry and restores balances.

---

## 20. Git Branch Strategy

This repository follows a structured **GitFlow-inspired branching strategy** where every major module is developed on an isolated branch before integration into `develop` and release to `main`. See [`docs/BRANCH_STRATEGY.md`](docs/BRANCH_STRATEGY.md) for full details.

```mermaid
gitGraph
    commit id: "Initial commit (LICENSE & .gitignore)"
    branch develop
    checkout develop
    branch feature/database-integration
    checkout feature/database-integration
    commit id: "feat(db): SQLAlchemy models, schemas & Alembic migrations"
    checkout develop
    merge feature/database-integration
    branch feature/authentication
    checkout feature/authentication
    commit id: "feat(auth): JWT security, multi-shop guard & store mode switcher"
    checkout develop
    merge feature/authentication
    branch feature/customer-udhaar-ledger
    checkout feature/customer-udhaar-ledger
    commit id: "feat(ledger): customer khata, paise transactions & reversals"
    checkout develop
    merge feature/customer-udhaar-ledger
    branch feature/inventory-management
    checkout feature/inventory-management
    commit id: "feat(inventory): milli-unit stock engine & quick restock UI"
    checkout develop
    merge feature/inventory-management
    branch feature/voice-assistant
    checkout feature/voice-assistant
    commit id: "feat(voice): Hindi/Hinglish NLP copilot & ElevenLabs/Neural TTS"
    checkout develop
    merge feature/voice-assistant
    branch feature/excel-sync-and-reports
    checkout feature/excel-sync-and-reports
    commit id: "feat(excel): live 6-sheet Excel sync, web studio & PDF receipts"
    checkout develop
    merge feature/excel-sync-and-reports
    branch feature/frontend-dashboard-ui
    checkout feature/frontend-dashboard-ui
    commit id: "feat(ui): AppLayout, store mode bar, API client & test suites"
    checkout develop
    merge feature/frontend-dashboard-ui
    branch fix/single-voice-tts-and-excel-sync
    checkout fix/single-voice-tts-and-excel-sync
    commit id: "fix(voice): enforce single-stream TTS & resilient launcher"
    checkout develop
    merge fix/single-voice-tts-and-excel-sync
    branch docs/documentation
    checkout docs/documentation
    commit id: "docs: comprehensive README, architecture, API & governance docs"
    checkout develop
    merge docs/documentation
    checkout main
    merge develop tag: "v1.0.0"
```

| Branch Name | Purpose |
| :--- | :--- |
| `main` | Stable, production-ready release baseline |
| `develop` | Primary integration branch combining all verified features |
| `feature/database-integration` | 12 SQLAlchemy models, Pydantic paise/milli-unit schemas & Alembic migrations |
| `feature/authentication` | PBKDF2 + JWT auth, multi-shop isolation guard, login UI & store mode datasets |
| `feature/customer-udhaar-ledger` | Customer Khata CRUD, Udhaar/Repayment ledger, expenses & immutable reversals |
| `feature/inventory-management` | Unit-converting inventory service, low-stock alerts & 1-tap restock UI |
| `feature/voice-assistant` | Hindi/Hinglish multi-clause NLP parser, ElevenLabs/Neural TTS & Voice Copilot UI |
| `feature/excel-sync-and-reports` | Live 6-sheet `.xlsx` auto-sync, Web Excel Studio, `EXCEL.EXE` bridge & PDF receipts |
| `feature/frontend-dashboard-ui` | Core React layout, brand components, Axios interceptors, launcher & automated tests |
| `fix/single-voice-tts-and-excel-sync` | Single-voice audio playback guarantee & cross-directory launcher resilience |
| `docs/documentation` | Professional README, architecture/API specs, and open-source governance files |

---

## 21. Development Workflow

1. Create a feature or fix branch off `develop`:
   ```bash
   git checkout develop
   git checkout -b feature/your-feature-name
   ```
2. Implement changes and add unit/integration tests in `backend/tests/` or `frontend/src/test/`.
3. Verify all tests and TypeScript compilation pass:
   ```bash
   .\backend\.venv\Scripts\python.exe -m pytest backend/tests -v
   npm test
   npm run build
   ```
4. Commit using **Conventional Commits** (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`) and open a Pull Request targeting `develop`.

---

## 22. Future Enhancements

- 📱 **Progressive Web App (PWA) Offline Queue:** Cache voice transcripts locally in IndexedDB when internet connectivity drops and sync automatically upon reconnection.
- 🧾 **UPI Dynamic QR Code on PDF Receipts:** Embed a merchant UPI payment QR code (`upi://pay?pa=...&am=...`) directly inside generated WhatsApp PDF receipts.
- 📷 **Supplier Bill OCR:** Snap a photo of a wholesale distributor invoice to bulk-update inventory stock counts alongside voice commands.
- 🗣️ **Regional Indian Languages:** Expand phonetic keyword dictionaries to Marathi, Gujarati, Tamil, Telugu, and Bengali.

---

## 23. Known Limitations

- **Browser Web Speech API Support:** Live microphone speech-to-text (`webkitSpeechRecognition`) works best in Chromium-based browsers (Google Chrome, Microsoft Edge). Other browsers can use the audio file upload fallback (`POST /voice/transcribe`) or text/preset input.
- **Desktop Excel & Clipboard Integration:** Direct `EXCEL.EXE` window launching (`POST /reports/open-excel`) and PowerShell file-to-clipboard copying (`Set-Clipboard -Path`) are optimized for local Windows desktop environments; on cloud/non-Windows hosts, the app automatically falls back to browser `.xlsx` and `.pdf` file downloads.

---

## 24. Contributing Guidelines

Contributions are welcome! Please read [`CONTRIBUTING.md`](CONTRIBUTING.md) and our [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) before submitting a pull request.

---

## 25. License

This project is licensed under the **MIT License** — see the [`LICENSE`](LICENSE) file for complete details.

---

## 26. Contact and Author Information

- **Author:** Ansh Kumar ,Harsh Pal, Dipika Mourya
- **GitHub:** [@anshk579602](https://github.com/anshk579602), [@harshpal8447-star](https://github.com/harshpal8447-star), [dipikamourya9721-ctrl](https://github.com/dipikamourya9721-ctrl)
- **Repository:** [https://github.com/anshk579602/dukan_sathi_Ai](https://github.com/anshk579602/dukan_sathi_Ai)
