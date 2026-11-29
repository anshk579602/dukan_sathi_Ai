# DukaanSathi AI — Git Branch Strategy & Workflow Guide

This document defines the Git branching architecture and merge policy used in the **DukaanSathi AI** repository (`https://github.com/anshk579602/dukan_sathi_Ai`).

---

## 1. Branch Hierarchy

We follow an industry-standard **GitFlow-inspired branching strategy**:

### Core Long-Lived Branches
- **`main`**: Production-ready, stable release code. Every merge into `main` comes from a verified `develop` state where all backend (`pytest`) and frontend (`vitest` + `tsc`) checks pass.
- **`develop`**: Primary integration branch where individual feature, fix, and documentation branches are merged and tested together.

### Feature, Fix & Documentation Branches
Every independent module in DukaanSathi AI is isolated into its own dedicated branch created off `develop`:

| Branch Name | Scope & Modules Included |
| :--- | :--- |
| `feature/database-integration` | SQLAlchemy 2.0 database engine (`database.py`), 12 normalized ORM models (`models.py`), Pydantic v2 paise/milli-unit schemas (`schemas.py`), environment config (`config.py`), and Alembic migrations (`alembic/`). |
| `feature/authentication` | PBKDF2-HMAC-SHA256 password hashing, JWT Bearer auth, multi-shop `X-Shop-Id` guard & rate limiter (`security.py`), Auth/Shop router (`routers/auth.py`), store-mode switcher (`kirana`, `sabzi`, `cafe`), `AuthContext.tsx`, and `AuthPage.tsx`. |
| `feature/customer-udhaar-ledger` | Paise-exact double-entry ledger & reversal service (`transaction_service.py`), customer & transaction routers (`customers.py`, `transactions.py`), `CustomersPage.tsx`, `UdhaarLedgerPage.tsx`, `TransactionsPage.tsx`, and `ExpensesPage.tsx`. |
| `feature/inventory-management` | Unit-converting inventory service (`inventory_service.py`), product & stock movement router (`routers/inventory.py`), and `InventoryPage.tsx` with 1-tap restock (`+5`, `+10`) and low-stock filtering. |
| `feature/voice-assistant` | Multi-clause Hindi/Hinglish/Devanagari NLP parser (`ai_voice_service.py`), ElevenLabs Multilingual v2 & Neural Hindi HD TTS + PDF receipt builder (`tts_and_pdf_service.py`), voice router (`routers/voice.py`), 9-state `VoiceAssistantPanel.tsx`, and `VoiceAssistantPage.tsx`. |
| `feature/excel-sync-and-reports` | 6-sheet OpenPyXL workbook auto-sync & `EXCEL.EXE` desktop bridge (`excel_service.py`), financial reporting service (`reporting_service.py`), reports router (`routers/reports.py`), `LiveExcelViewer.tsx`, `ExcelManagerPage.tsx`, `DashboardPage.tsx`, and `ReportsAndSettingsPages.tsx`. |
| `feature/frontend-dashboard-ui` | Core React 18 + TypeScript + Tailwind shell (`App.tsx`, `AppLayout.tsx`, `CommonUI.tsx`, `ToastContext.tsx`, `api.ts`, `types/index.ts`), SVG/JPG brand logos, full-stack launcher (`run-app.mjs`, `render.yaml`), and automated test suites (`test_api.py`, `App.test.tsx`). |
| `fix/single-voice-tts-and-excel-sync` | Ensures single-stream non-overlapping ElevenLabs/Neural voice playback, PDF clipboard attachment workflow, and cross-directory launcher resilience. |
| `docs/documentation` | Comprehensive `README.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CHANGELOG.md`, `docs/ARCHITECTURE.md`, `docs/API_DOCUMENTATION.md`, and `docs/BRANCH_STRATEGY.md`. |

---

## 2. Branching & Merging Rules

1. **Never Force Push (`--force`)**: Existing commit history on `origin/main` and `origin/develop` is strictly preserved.
2. **Non-Fast-Forward Feature Merges (`--no-ff`)**: Feature branches are merged into `develop` using `git merge --no-ff` to preserve a clear audit trail of which commits belong to each feature module.
3. **Secret & Artifact Protection**: `.env` files, API keys, `.venv/`, `node_modules/`, `__pycache__/`, and local `.db` / `.xlsx` files must never be staged or committed.
