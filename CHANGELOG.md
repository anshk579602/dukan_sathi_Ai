# Changelog

All notable changes to **DukaanSathi AI** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [1.1.0] - 2026-11-30

### Added
- **Exact Number & Phone Digit Parser** (`backend/app/services/number_parser.py`, `frontend/src/utils/numberParser.ts`): Preserves exact non-round rupee figures and decimals (`250`, `145.5`, `"dhaai sau"`, `"sawa sau"`) and supports chunked 10-digit Indian mobile capture across multi-turn prompts (`awaiting_customer_phone`).
- **Multi-Item Bulk Inventory & Dual Rates** (`backend/app/services/ai_voice_service.py`, `inventory_service.py`): Supports bulk stock additions with inline or follow-up `purchase_price` and `selling_price` capture (`awaiting_stock_rates`).
- **Dedicated WhatsApp Receipt Workflow & Auto-Attachment** (`backend/app/services/whatsapp_receipt_service.py`, `tts_and_pdf_service.py`, `frontend/src/services/api.ts`): Automatic PDF generation, fast Win32 `CF_HDROP` clipboard placement with PowerShell `-STA` fallback, browser download, and Web Share API attachment support.
- **Shop-Aware Dynamic Voice Guide & Intro Splash** (`frontend/src/components/ui/IntroSplash.tsx`, `DynamicVoiceGuide.tsx`, `utils/shopVoiceSuggestions.ts`).
- **Upgrade Regression Suite** (`backend/tests/test_upgrades.py` & expanded `frontend/src/test/App.test.tsx`).

### Fixed
- **Strict Balance Deduction vs Udhaar Addition Direction**: Ensured deduction phrases (`ghata`, `ghata do`, `ghatao`, `kam`, `kam kardo`, `kaat do`, `minus`, `deduct`, `wapas`, `jama`, Devanagari & STT variations) strictly resolve to `repayment` and decrease balances, including LLM grounding guards (`_ground_llm_actions`), decimal clause preservation, and `awaiting_missing_customer` follow-ups.
- **Restored Automatic WhatsApp PDF Receipt Attachment**: Fixed clipboard timeout/focus loss on Windows and frontend fallback requests (`copy_to_clipboard`) when triggering khata updates with a valid 10-digit customer phone.
- **Launcher Hot-Reload & Version Check**: Added `--reload --reload-dir app` in `start-all.ps1` / `run-app.mjs` and `/health` `nlp_version` verification.

---

## [1.0.0] - 2026-11-29

### Added
- **Multi-Action Hindi, Hinglish & English Voice Engine** (`backend/app/services/ai_voice_service.py`):
  - Decomposes compound shopkeeper commands into multiple independent actions (`credit_sale`, `repayment`, `cash_sale`, `stock_add`, `low_stock_alert`, `expense`, `query_udhaar`, `query_daily_summary`, `query_low_stock`, `send_whatsapp_receipt`, `open_excel_file`, `undo_last_transaction`, `switch_store_mode`, `navigate_page`).
  - Devanagari-to-Roman phonetic transliteration and fuzzy entity matching for Indian customer names and grocery items.
- **Single-Stream ElevenLabs Multilingual v2 & Neural Hindi HD Voice Feedback** (`backend/app/services/tts_and_pdf_service.py`):
  - High-clarity Hindi/Hinglish MP3 synthesis (`POST /voice/tts-audio`) using ElevenLabs `eleven_multilingual_v2` with automatic fallback to Microsoft Neural Hindi HD (`hi-IN-SwaraNeural`).
  - Runtime ElevenLabs API key and Voice ID configuration modal in the frontend UI.
- **Official WhatsApp PDF Receipt Generator & Clipboard Bridge**:
  - Generates branded PDF 1.4 receipts (`DukaanSathi_Receipt_<Customer>.pdf`), copies the PDF file directly to the Windows Clipboard (`Set-Clipboard -Path`), and opens WhatsApp chat for instant `Ctrl + V` document sharing.
- **Live 6-Sheet Excel Auto-Sync & Web Excel Sheet Studio (`/excel`)** (`backend/app/services/excel_service.py`, `frontend/src/components/excel/LiveExcelViewer.tsx`):
  - In-place synchronization with `dukaansathi_store_data.xlsx` across `Daily_Summary`, `Customers_Khata`, `Transactions_Ledger`, `Inventory_Stock`, `Expenses`, and `Voice_Commands_Log`.
  - Browser-based spreadsheet viewer with inline cell editing (`PATCH /reports/excel-update-row`) and 1-click desktop `EXCEL.EXE` launching (`POST /reports/open-excel`).
- **Paise-Exact Ledger & Milli-Unit Inventory Engine**:
  - 12 normalized SQLAlchemy 2.0 tables with integer `paise` currency storage, integer `milli-unit` stock quantities, idempotency keys, and immutable transaction reversals (`POST /transactions/{id}/reverse`).
- **1-Tap Store Mode Switcher**:
  - Instant demo datasets for **Kirana Store**, **Sabzi Shop**, and **Small Cafe** (`POST /shops/switch-mode`) plus **Reset Demo**.
- **Comprehensive Test Suites & Documentation**:
  - Automated backend Pytest integration tests (`backend/tests/test_api.py`) and frontend Vitest tests (`frontend/src/test/App.test.tsx`).
  - Complete `README.md`, `docs/ARCHITECTURE.md`, `docs/API_DOCUMENTATION.md`, and `docs/BRANCH_STRATEGY.md`.

### Fixed
- Eliminated duplicate overlapping voice output by consolidating all TTS playback into a single MP3 stream on the frontend.
- Added cross-directory path resolution in `run-app.mjs` and `@rollup/wasm-node` compatibility for Windows Smart App Control environments.
