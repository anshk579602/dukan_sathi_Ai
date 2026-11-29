# Contributing to DukaanSathi AI

Thank you for your interest in contributing to **DukaanSathi AI** (*"Bolkar hisaab, bina rukawat dukaan"*). We welcome improvements to Hindi/Hinglish voice parsing, accounting features, UI accessibility, and documentation.

---

## 1. Getting Started

1. **Fork** the repository on GitHub (`https://github.com/anshk579602/dukan_sathi_Ai`).
2. **Clone** your fork locally:
   ```bash
   git clone https://github.com/<your-username>/dukan_sathi_Ai.git
   cd dukan_sathi_Ai
   ```
3. **Set up Backend & Frontend**:
   ```bash
   # Backend setup
   cd backend
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -e ".[dev]"
   cd ..

   # Frontend setup
   cd frontend
   npm install
   cd ..
   ```

---

## 2. Branching & Commit Conventions

Always branch off `develop` using our naming convention:

- `feature/<feature-name>` — New features or capabilities
- `fix/<bug-name>` — Bug fixes
- `docs/<topic>` — Documentation updates
- `refactor/<module-name>` — Internal code improvements without behavior change

### Conventional Commit Messages
Write clear commit messages following the format:
- `feat(voice): support Hinglish stock restock commands`
- `fix(ledger): prevent repayment exceeding outstanding udhaar balance`
- `docs(api): document /reports/receipt-pdf payload`

---

## 3. Core Engineering Invariants

Before submitting a Pull Request, verify that your changes respect our core domain rules:

1. **Integer Paise & Milli-Unit Arithmetic**: Never use floating-point math for monetary balances or stock counts. Use `rupees_to_paise()`, `paise_to_rupees()`, `qty_to_milli()`, and `milli_to_qty()` in `backend/app/schemas.py`.
2. **No Hallucinated Quantities**: In `ai_voice_service.py`, if a user mentions item names in a credit sale without explicit quantities (*"Ramesh ke khaate mein 250 rupaye chini aur dal ke likh do"*), keep `quantity=None` so inventory stock is not falsely deducted.
3. **Single-Voice Audio Output**: Only one audio response stream (`POST /voice/tts-audio` via ElevenLabs Multilingual v2 or Microsoft Neural Hindi HD) should play per voice command.
4. **Multi-Shop Isolation**: Every database query must filter by `shop_id` obtained from `get_current_shop`.

---

## 4. Running Tests & Verification

All Pull Requests must pass backend and frontend test suites plus the TypeScript production build:

```bash
# Backend Pytest suite
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -v

# Frontend Vitest suite
npm test

# Frontend TypeScript & Vite production build
npm run build
```

---

## 5. Submitting a Pull Request

1. Push your branch to your fork:
   ```bash
   git push origin feature/your-feature-name
   ```
2. Open a Pull Request against the `develop` branch.
3. Describe the problem solved, the modules changed, and test results.
