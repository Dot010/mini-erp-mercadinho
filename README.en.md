# Balcão: a mini ERP for neighborhood grocery stores

[![CI](https://github.com/Dot010/mini-erp-mercadinho/actions/workflows/ci.yml/badge.svg)](https://github.com/Dot010/mini-erp-mercadinho/actions/workflows/ci.yml) · 🇧🇷 [Leia em português](README.md)

Products, stock with full history, a point-of-sale screen with a barcode reader, a self-checkout kiosk, an owner dashboard and background reports.

**Live demo:** https://mini-erp-lemon.vercel.app (one-click login buttons for each role; data resets every day with 30 days of sample sales). API docs: [`/api/docs/`](https://mini-erp-lemon.vercel.app/api/docs/).

![A sale at the checkout: barcode, scale label, Pix and receipt](docs/telas/caixa.gif)

More screens in the [Portuguese README](README.md#telas).

## Roles
| Role | Can |
|---|---|
| **Owner** | everything, plus cancel sales, the daily dashboard and period reports (CSV) |
| **Cashier** | sell (including store credit, "fiado"), see their own sales, approve 18+ items at the kiosk |
| **Stock clerk** | create products, register stock in/out |
| **Kiosk** | self-checkout with Pix or card; 18+ items need a staff approval |

## Stack
Python, Django, Django REST Framework, PostgreSQL, Celery + Redis · React, TypeScript, Vite · Docker Compose, GitHub Actions · Vercel + Neon.

## Technical highlights
- **No negative stock under concurrency:** business rules live in `services.py`, inside `transaction.atomic` with `select_for_update`.
- **Reports off the request:** saved as *pending*, computed by Celery; the task is queued with `transaction.on_commit` and receives only the id.
- **Hardened login:** per-IP throttling, temporary account lockout, optional Cloudflare Turnstile after 3 failures, tokens that expire after 8 hours.
- **Payments as a state machine:** Pix and card charges start *pending* and only become a sale when *approved*; approval is idempotent, the Pix QR follows the Central Bank BR Code (CRC16), and the provider sits behind a Strategy interface (simulated for now).
- **Sold by weight:** 3-decimal quantities, scale labels (EAN-13 starting with 2, weight inside, check digit verified) and the same half-up rounding on server and client.
- **Store credit ("fiado") with no stored balance:** the debt is always purchases minus payments, computed with subqueries (a JOIN + Sum would multiply rows); the credit limit is checked with the customer row locked.
- **Real Pix via Mercado Pago (optional):** idempotency key, HMAC-signed webhook, and the status is always re-checked against the provider's API instead of trusting the webhook body.
- **AI assistant (optional):** tool calling with read-only functions only; the kiosk re-validates every suggested product against the database; daily and per-minute limits keep the cost in check.
- **Money in integer cents on the front end** (no `0.1 + 0.2` surprises).
- **Testing pyramid:** 244 Django tests (~97% coverage), Vitest + Testing Library on the front end, and one Playwright end-to-end test of the main flow. CI also runs Ruff, `check --deploy`, migrations check, and builds the Docker images.
- **Decisions are written down** as [ADRs](docs/adr/README.md).

## Run it
- **Everything in Docker:** `cp .env.example .env`, then `docker compose --profile completo up -d --build`, and open http://localhost:8080. Create users with `docker compose exec api python manage.py popular_demo --senha <password> --historico`.
- **Development setup** (Python venv + Vite): see the [Portuguese README](README.md#primeira-vez-instalação).

## License
[MIT](LICENSE)
