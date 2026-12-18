# AGENTS.md: Electrolux Home Direct

Sources: codebase, HLD, verify reports. Every command below was copied from the file named next to it. None was run while writing this file ("declared, not run").

## What this is

Electrolux Home Direct (R1 delivery pilot) is a direct-to-consumer appliance ordering and delivery product. A customer checks postcode eligibility, picks a delivery window, runs a fit check, and pays at checkout, which holds capacity. The order then flows to a crew job sheet, dispatch scan, asset registration, payment capture, notifications, proof of delivery and a delivered notice. After delivery a customer or care agent can report damage, and a policy evaluation returns an informational decision. The scope is FR-001 to FR-016 (README.md, `backend/tests/test_deferred_scope_guard.py`).

## Repository layout

| Path | Owns |
|---|---|
| `backend/` | FastAPI modular monolith, Python package `app` (`backend/pyproject.toml`) |
| `backend/app/routers/` | HTTP resources. `__init__.py` is the only place routers are listed |
| `backend/app/services/` | Business logic, one module per capability |
| `backend/app/repositories/` | Database access |
| `backend/app/models/` | SQLAlchemy models (`base.py`, `commerce.py`, `fulfilment.py`, `platform.py`, `policy.py`, `user.py`) |
| `backend/app/schemas/` | Pydantic request/response models |
| `backend/app/adapters/` | Interfaces to partner systems (PIM, ERP, TMS capacity and job, PSP, messaging, consent, asset registration, service management, evidence storage). `adapters/stubs/` holds the only implementations |
| `backend/app/workers/` | Background loop (`runner.py`), handler registry (`registry.py`) and `handlers/` |
| `backend/app/seeds/`, `backend/app/seed.py` | Seed modules and the seed entry point |
| `backend/app/core/`, `backend/app/middleware/` | Auth deps, errors, logging, metrics, rate limit, correlation and error middleware |
| `backend/app/templates/` | Sandbox payment HTML pages |
| `backend/alembic/` | Migrations (`versions/0001_initial.py`, `0002_notification_kind.py`) |
| `backend/tests/` | pytest suite (`conftest.py`, `helpers.py`, `factories/`) |
| `frontend/` | React SPA (Vite, TypeScript, Tailwind) |
| `tests/e2e/` | Playwright specs. `playwright.config.ts` and a root `package.json` sit at the repo root |
| `.github/workflows/ci.yml` | CI |
| `.handoff/` | Per-task handoff notes (`TASK-*.md`) |
| `docker-compose.yml`, `docker-compose.postgres.yml` | Container packaging |
| `start.sh`, `stop.sh`, `start.bat`, `stop.bat` | Local launcher |

Stack (from manifests): Python >=3.11; fastapi >=0.110, sqlalchemy >=2.0, alembic >=1.13, pydantic >=2.5, pydantic-settings, bcrypt, PyJWT, structlog, httpx. Dev extras: pytest, pytest-cov, ruff, mypy. Optional `postgres` extra: psycopg. Frontend: react ^18.3.1, react-router-dom ^7.18.8, vite ^6, vitest ^5.1.2, tailwindcss ^3.4, typescript ~5.6.3; Node `^20.19.0 || >=22.12.0`.

## Run it

Required tools: Python 3.11+, Node and npm in the range above, bash (Git Bash on Windows), curl (`start.sh`, README.md).

Clean start (`start.sh`):
```
./start.sh      # Windows: start.bat
./stop.sh       # stops only the PIDs recorded in .pids
```
`start.sh` picks the first free backend port from 9000 and frontend port from 5173, copies `backend/dev.env` to `backend/.env` if absent (and generates a fresh `JWT_SECRET_KEY` on that first copy), creates `backend/.venv`, runs `python -m pip install --quiet .`, `python -m alembic upgrade head` and `python -m app.seed`, then starts uvicorn, `python -m app.workers.runner` and the Vite dev server (`npm ci` if `frontend/node_modules` is absent). It sets `CORS_ORIGINS` to the chosen frontend port.

Each surface alone: `backend/run.sh` (add `--worker` for the worker loop; `PORT`/`HOST` env), `frontend/run.sh` (`BACKEND_PORT`, `PORT` env).

URLs: app `http://localhost:5173`, API `http://localhost:9000/api/v1`, docs `/api/v1/docs` (and `/openapi.json`), health `/health` and `/health/ready`, `/metrics`. Docs are off when `ENVIRONMENT` is production-like.

Docker (`docker-compose.yml`, `backend/docker-entrypoint.sh`):
```
docker compose up --build        # backend :9000, frontend (nginx) :80, SQLite on the backend-data volume
docker compose -f docker-compose.yml -f docker-compose.postgres.yml up --build
```
The backend container runs `alembic upgrade head`, then `python -m app.seed` when `SEED_ON_START` is true. The compose files start no worker; run `python -m app.workers.runner` in the backend image. The frontend image forwards `/api/` to `BACKEND_HOST` (default `backend`) on port 9000 (`frontend/nginx/default.conf.template`).

Logs: `.logs/backend.log`, `.logs/worker.log`, `.logs/frontend.log` when started with `start.sh`. Backend logging is configured in `backend/app/core/logging.py`; `DEBUG` is passed to `configure_logging` in `app/main.py`.

## Test and check commands

| Purpose | Command | Defined in |
|---|---|---|
| Backend tests | `cd backend && .venv/bin/python -m pytest -q` | README.md; `backend/pyproject.toml` (`testpaths = ["tests"]`) |
| One backend test file | `cd backend && .venv/bin/python -m pytest -q tests/test_order_service.py` | pytest usage |
| Backend coverage (CI) | `pytest --cov=app -q` | `.github/workflows/ci.yml` |
| Backend lint / types | `ruff check app tests`, `mypy app` | `.github/workflows/ci.yml`, `backend/mypy.ini` |
| Frontend unit | `cd frontend && npx vitest --run` (or `npm test`) | `frontend/package.json`, ci.yml |
| One frontend test file | `cd frontend && npx vitest --run src/__tests__/LoginPage.test.tsx` | vitest usage |
| Frontend lint / types / build | `npm run lint`, `npm run type-check`, `npm run build` | `frontend/package.json` |
| Browser e2e | `cd frontend && npm run e2e` (runs `cd .. && npx playwright test`) or `npx playwright test` from the repo root | `frontend/package.json`, `playwright.config.ts` |

Test setup:
- `backend/tests/conftest.py` sets `DATABASE_URL=sqlite://` (in-memory) and `ENVIRONMENT=development` before the app imports, so tests never touch the dev database. Extend its fixtures; do not add a second database setup.
- CI runs the backend against Postgres 16 (`ci.yml`); local tests use SQLite.
- Playwright (`playwright.config.ts`) writes JUnit to `test-results/e2e-junit.xml`, runs one worker, and starts the backend itself through `tests/e2e/support/start-backend.sh` (throwaway `backend/e2e.db`, deleted before each run, migrated and seeded, login rate limit off) plus the Vite dev server (`E2E_BACKEND_PORT` default 9000, `E2E_FRONTEND_PORT` default 5173; both ports must be free). Chromium must be installed for Playwright.
- `tests/e2e/_pipeline_guard.ts` is imported by the specs; specs declare expected API errors with `apiGuard.allow`.
- `backend/tests/test_pipeline_*.py` and `frontend/src/__pipeline_smoke__/` check import resolution, migration parity, seed runs and a smoke journey. Some of those tests call `pytest.skip` when the migrations or seed fail, so a skip there signals a real problem upstream.

## Configuration

Settings are read in `backend/app/config.py` (`Settings`, `get_settings()`); defaults live there. Local values are in `backend/dev.env` (copied to `backend/.env`); the template is `backend/.env.example`. Names read: `DATABASE_URL`, `ENVIRONMENT`, `DEBUG`, `SEED_ON_START`, `CHECK_MIGRATIONS_ON_START`, `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `JWT_EXPIRE_MINUTES`, `SESSION_INACTIVITY_MINUTES`, `CORS_ORIGINS`, `SEED_DEFAULT_PASSWORD`, `BCRYPT_ROUNDS`, `EVIDENCE_SIGNING_KEY`, `PARTNER_CALLBACK_SECRET`, `EVIDENCE_STORAGE_DIR`, `EVIDENCE_MAX_BYTES`, `EVIDENCE_ALLOWED_TYPES`, `EVIDENCE_URL_TTL_SECONDS`, `QUOTE_HOLD_MINUTES`, `FIT_DOORWAY_MARGIN_MM`, `FIT_VENTILATION_MIN_MM`, `MARKET`, `CURRENCY`, `LOCALE`, `STATUTORY_PERIOD_DAYS`, `CAPTURE_EVENT` (`dispatch` or `delivery`), `SUPPORT_HOURS`, `SUPPORT_PHONE`, `SUPPORT_EMAIL`, `SUPPORT_CHANNELS`, `ADAPTER_MODE` (only `stub`), `LOGIN_RATE_LIMIT_ENABLED`, `LOGIN_RATE_LIMIT_ATTEMPTS`, `LOGIN_RATE_LIMIT_WINDOW_SECONDS`, `IDEMPOTENCY_TTL_HOURS`, `WORK_LEASE_SECONDS`, `WORK_MAX_ATTEMPTS`. Frontend (`frontend/.env.example`, optional): `VITE_API_URL` (leave unset), `BACKEND_PORT` (dev proxy target). Compose also uses `BACKEND_HOST`.

Production-like `ENVIRONMENT` values are `production`, `prod`, `staging`, `live`, `preprod`. In those, startup validation rejects `DEBUG=true`, placeholder or short secrets and `*` in `CORS_ORIGINS`; seeding on start is skipped and sandbox PSP routes and docs are not mounted (`config.py`, `app/main.py`, `app/routers/__init__.py`). Do not use `dev.env` values outside a developer machine.

## Database, seed and reset

- Engine: SQLite by default (`sqlite:///./app.db`); Postgres via `postgresql+psycopg://...` with `pip install ".[postgres]"`. Alembic reads `DATABASE_URL` in `backend/alembic/env.py`. On startup the app checks the DB is at migration head (`CHECK_MIGRATIONS_ON_START`).
- Add a migration: change the model in `backend/app/models/`, add a file in `backend/alembic/versions/` that follows `0002_notification_kind.py`, then `alembic upgrade head`. `backend/tests/test_pipeline_migration_parity.py` compares models and migrations.
- Seed: `python -m app.seed` (`backend/app/seed.py`) runs `alembic upgrade head`, then runs each module in `backend/app/seeds/` in ascending `ORDER` (10 personas, 20 policy/config, 30 catalogue/capacity, 40 orders/assets, 90 later fixtures). Seed modules expose `ORDER` and an idempotent `seed(db)` that does not commit (per `.handoff/TASK-1.md`; `test_seeder_idempotent` in `tests/test_asset_acceptance.py` covers the asset seeder). Seeding twice is intended to be safe: read from the code, not run.
- Default users (all use the password in `SEED_DEFAULT_PASSWORD`, default defined in `config.py` and `backend/dev.env`; personas in `backend/app/seeds/personas.py`): `daniel@homedirect.test` and `lena@homedirect.test` (customer), `sara.care@homedirect.test` (care), `crew.lead@homedirect.test` (crew), `admin@homedirect.test` (admin). Sample orders `HD-SAMPLE-0001` to `0005`. Postcode `HD1 1AA` has delivery windows; `ZZ9 9ZZ` has none.
- Reset: delete the SQLite file (`backend/app.db`, or `backend/e2e.db` for e2e), or `docker compose down -v` to drop the `backend-data` volume, then run `python -m alembic upgrade head` and `python -m app.seed`.
- Uploaded evidence files are stored under `EVIDENCE_STORAGE_DIR` (`backend/storage/evidence` by default, gitignored).

## API

- Prefix: `/api/v1`, defined as `API_PREFIX` in `backend/app/routers/__init__.py` and applied in `app/main.py`. Routers declare resource paths only. `/health`, `/health/ready` and `/metrics` are mounted without the prefix.
- Frontend: `frontend/src/lib/api-client.ts` builds `API_BASE` (`VITE_API_URL` or `/api/v1`) once; calls use relative paths such as `/orders`. Vite proxies `/api` to the backend (`frontend/vite.config.ts`).
- Router modules: `auth`, `config`, `catalogue`, `capacity`, `fit` (`/fit-checks`), `damage_cases`, `evidence`, `checkout`, `job_sheets`, `payments`, `orders`, `dispatch`, `assets`, `delivery_evidence`, `order_status`, `policy` (`/damage-cases/{case_id}/evaluations`); `sandbox_psp` (`/sandbox/psp`) only outside production-like environments.
- Auth: bearer JWT from `POST /auth/login`; roles `customer`, `care`, `crew`, `admin` via `require_roles` in `app/core/deps.py`. Login is rate limited per IP. Errors are `{"detail": ...}`. Mutating calls accept an `Idempotency-Key` header (`IdempotencyService`).
- Add an endpoint: schema in `app/schemas/`, logic in `app/services/`, queries in `app/repositories/`, route in `app/routers/<name>.py`, register in `app/routers/__init__.py` `api_routers`, then the frontend wrapper in `frontend/src/lib/api/` and types in `frontend/src/types/`.
- Background work: services publish outbox events and enqueue work; `app/workers/runner.py` leases and processes them with handlers registered in `app/workers/registry.py` (`app/workers/handlers/`).

## Frontend

- Routes are defined in `frontend/src/routes.ts` (`ROUTES`, `ROUTE_DEFS` with page file name, layout `shopper|crew|care` and allowed roles); `src/App.tsx` renders them and `components/auth/RequireAuth.tsx` guards them. Pages: `src/pages/`; components grouped by area in `src/components/`; shared state in `src/lib/` (`auth-context`, `config-context`, `shopping-state`); styling is Tailwind (`tailwind.config.js`, `src/index.css`) plus small per-area CSS files.
- Add a page: create `src/pages/<Name>Page.tsx`, add a path to `ROUTES` and an entry to `ROUTE_DEFS` with `page` equal to the file name, add an API wrapper in `src/lib/api/` if needed, and a test in `src/__tests__/`.
- Routes: `/`, `/delivery-window`, `/fit-check`, `/checkout`, `/orders`, `/orders/:orderId`, `/orders/:orderId/report-damage`, `/crew/jobs`, `/crew/jobs/:orderId`, `/care`, `/care/orders/:orderId`, `/care/cases/:caseId`, `/login`.
- Shared UI building blocks are in `src/components/ui/`; reuse them for look and feel.

## Rules: do not break these

1. **Mount routers only in `backend/app/routers/__init__.py`, under `/api/v1`.** Routers declare resource paths without the prefix. Reason: one agreed prefix, and the frontend client assumes it. Check: `backend/tests/test_deferred_scope_guard.py` (`test_every_business_route_is_under_api_v1`). Source: code.
2. **Keep the layering: router -> service -> repository.** Routers do not import `app.repositories`, and repositories do not import services or routers. Reason: keeps business rules and transactions in services. Check: search imports under `backend/app/routers` and `backend/app/repositories`. Source: code, HLD.
3. **Services flush but never commit; the caller commits.** Audit, outbox and work-queue services write in the same transaction as the business change. Reason: state, audit and outbox event must succeed or fail together. Source: HLD, `.handoff/TASK-1.md`.
4. **Reuse the shared helpers instead of rewriting them:** `app.database.get_db`, `app.core.deps` (`get_current_user`, `get_auth_context`, `require_roles`, `get_correlation_id`), `AuditService`, `OutboxService`, `WorkQueueService`, `IdempotencyService`. Source: `.handoff/TASK-1.md`, code.
5. **Read configuration only through `app/config.py` `get_settings()`.** Every business value (market, currency, periods, support details) is configuration. The only direct `os.environ` use in `app/` is `app/seed.py` setting `DATABASE_URL` for Alembic. Reason: production-like validation lives in `Settings`. Source: code.
6. **Partner systems are reached only through the adapter interfaces in `backend/app/adapters/`;** the stubs in `adapters/stubs/` are the only implementations and `ADAPTER_MODE` accepts only `stub`. Reason: services depend on protocols so real partners can replace stubs without service changes. Source: HLD, code.
7. **Change the schema only through Alembic migrations in `backend/alembic/versions/`.** Reason: startup refuses a database that is not at head. Check: `backend/tests/test_pipeline_migration_parity.py`. Source: code.
8. **Frontend network calls go only through `frontend/src/lib/api-client.ts`** with relative paths; never hard-code `/api/v1` or an absolute URL in pages. Source: code.
9. **Never commit real secrets; `dev.env` values are for developer machines only.** Production-like environments reject placeholders (`config.py`). Source: code.
10. **Deferred scope: FR-017 to FR-041 are out of scope for this release. Do not implement them.** That covers exchanges, cancellations and rescheduling, recalls, returns and refunds, care timeline, self-registration, consumables, trade-in, circularity certificates and a My Appliances hub: no routes, tables, screens, queue types or state transitions. Check: `backend/tests/test_deferred_scope_guard.py`, which fails on deferred words in route paths and checks work types. Source: HLD, code.
11. **The policy decision is informational (`execution_available: false`).** Do not add remedy execution. Source: README.md, delivery status report.
12. **The service-management adapter is a read-only reference/eligibility seam** with a 2-second timeout and at most one retry; do not add lifecycle commands, endpoints or tables for it. Check: `backend/tests/test_service_management_adapter.py`. Source: HLD.
13. **Payment uses the sandbox PSP with hosted fields; sandbox routes must not be mounted in production-like environments** (`sandbox_routers()` in `app/routers/__init__.py`). Check: `backend/tests/test_sandbox_psp_acceptance.py`. Source: code.
14. **Payment capture timing comes from `CAPTURE_EVENT`** (`dispatch` or `delivery`, default `delivery`); do not hard-code it. Source: code.

## Known state

- Last recorded results: pytest 436 passed, 0 failed, 0 skipped on SQLite (`.verification/pytest.xml`); vitest 149 passed across 26 files (`.verification/vitest.xml`); Playwright 18 passed (`.verification/playwright.xml`).
- Lowest backend coverage: `app/workers/runner.py` (about 67%) and `app/seed.py` (about 60%) per the verify quality report.
- Postgres is exercised only by CI (`ci.yml`); the recorded local runs used SQLite.
- `app/routers/assets.py` and `app/routers/capacity.py` import stub classes from `app/adapters/stubs/` directly, while services otherwise depend on the adapter protocols in `app/adapters/`.

## Reports and generated files

- Test results: `.verification/pytest.xml`, `.verification/vitest.xml`, `.verification/playwright.xml`; Playwright writes `test-results/e2e-junit.xml` on each run.
- Pass summaries: `.pass_summaries/contract_tests.md`, `.pass_summaries/deliverability_fixes.md`.
- Task handoff notes: `.handoff/TASK-*.md` (endpoint contracts and conventions per task).
- Graph of the codebase: `graphify-out/GRAPH_REPORT.md`, `graphify-out/graph.json`.
- Gitignored runtime files: `.pids`, `.logs/`, `*.db`, `backend/storage/`, `backend/.env`.
