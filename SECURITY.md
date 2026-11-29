# Security Policy

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `1.0.x` (`main`) | :white_check_mark: Supported |
| `< 1.0.0` | :x: Not Supported |

---

## Built-In Security Controls

**DukaanSathi AI** implements the following security architecture out of the box:

1. **Password Hashing**: Uses `PBKDF2-HMAC-SHA256` with 200,000 iterations and per-user cryptographic random salt (`backend/app/security.py`).
2. **JWT Authentication & Token Revocation**: Stateless Bearer JWTs signed with `HS256` and explicit logout token revocation (`REVOKED_TOKENS`).
3. **Strict Multi-Tenant Shop Isolation (`X-Shop-Id`)**: Every endpoint accessing customer, transaction, product, or report data validates that the authenticated user is a verified member of the target `shop_id`. Cross-shop access attempts return `HTTP 403 Forbidden` or `HTTP 404 Not Found`.
4. **Rate Limiting**: Sliding-window in-memory rate limiting protects authentication (`/auth/*`) and voice parsing (`/voice/*`) endpoints against brute-force and abuse.
5. **Credential Hygiene**: All API keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `ELEVENLABS_API_KEY`, `SECRET_KEY`) are loaded via environment variables (`.env`) and excluded from Git via `.gitignore`.

---

## Reporting a Vulnerability

If you discover a security vulnerability within DukaanSathi AI:

1. **Do NOT open a public GitHub issue.**
2. Contact the maintainer directly via GitHub profile [@anshk579602](https://github.com/anshk579602) with details of the reproduction steps and affected endpoint/component.
3. We will acknowledge receipt within 48 hours and work on a verified patch before public disclosure.
