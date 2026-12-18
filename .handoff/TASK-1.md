# TASK-1 handoff: scaffold, database, platform core

Base root: `/app/data/projects/bb89b07679a4/output/221c782d63c4/repos/electrolux-home-direct/backend/`. Run tests: `.venv/bin/python -m pytest -q`.

## Endpoints (all under `/api/v1`, mounted only via `app/routers/__init__.py` `api_routers`)
- `POST /auth/login` {email,password} -> `{access_token, token_type:"Bearer", expires_at, user{id,email,display_name,role}}`; 401 bad creds; 429 + `Retry-After` (per-IP, `LOGIN_RATE_LIMIT_*`)
- `POST /auth/logout` -> 204 (revokes session); `GET /auth/me` -> user
- `GET /config/public` -> market, currency, locale, statutory_period_days, support{hours,phone,email,channels}, capture_event{event,wording}
- Root (no prefix): `GET /health`, `GET /health/ready`, `GET /metrics`; docs `/api/v1/docs`, `/api/v1/openapi.json` (off in production-like envs)
- Errors are always `{"detail": ...}` (code string for coded domain errors; list for 422).

## Personas (`app/seeds/personas.py`, password = `SEED_DEFAULT_PASSWORD`, default `HomeDirect!2026`)
daniel@homedirect.test (customer), lena@homedirect.test (customer), sara.care@homedirect.test (care), crew.lead@homedirect.test (crew), admin@homedirect.test (admin).

## Seeder ORDER convention
Each module in `app/seeds/` exposes `ORDER: int` and `seed(db)` (idempotent, no commit). `app/seed.py` runs ascending ORDER: 10 personas, 20 policy/config, 30 catalogue/capacity, 40 orders/assets, 90 later fixtures. `python -m app.seed` runs `alembic upgrade head` first, then seeds. Startup seeds only when `SEED_ON_START=true` and env is not production-like.

## Shared dependencies (never re-implement)
- `app.database.get_db`; `app.core.deps`: `get_current_user`, `get_auth_context` (user+session), `require_roles(*roles)`, `get_correlation_id`
- Services (flush, never commit; caller commits): `AuditService.record(action, entity_type, entity_id, outcome, correlation_id, severity, actor=...)`, `OutboxService.publish(...)`, `WorkQueueService.enqueue(work_type, payload)`; `IdempotencyService.lookup(actor_id, endpoint, key, payload)` -> `(status, body)|None` (raises 409 `IDEMPOTENCY_KEY_REUSED`) then `.store(...)`
- Errors: `app.core.errors` (`AppError(code)`, `NotFoundError`, `ConflictError`, ...; code->HTTP map `ERROR_HTTP`)
- Workers: register with `app.workers.registry.register_event_handler(event_type, fn(db, event))` / `register_work_handler(work_type, fn(db, item))`; run `python -m app.workers.runner --once`. A failing outbox handler dead-letters the event (outbox has no attempt counter); work items retry up to `WORK_MAX_ATTEMPTS`.
- `app.core.timeutil.utcnow/UTCDateTime`, `app.core.security`, `DataRightsService` (submit/start/complete/reject/export_data/anonymise_user)
- Session model is `app.models.platform.Session` (import as `UserSession`).

## Schema (migration `0001_initial`, deviations in its docstring)
All LLD Appendix C tables + `asset` + `app_user`. Uuid ids; `customer_id` integer FK to `app_user.id`; `fit_check.order_line_id` nullable with `sku`,`customer_id`; unique `reference` on `orders` and `post_purchase_case` (HD-SAMPLE-0001 / HD-CASE-...); 0/1 flags are Boolean. Later tasks add only NEW revisions.

## Test fixtures (`tests/conftest.py`, `tests/helpers.py`, `tests/factories/`)
`db_session`, `seeded`, `client`, `auth_headers(email)`; `tests.helpers.login(client, email)`; factories `make_user/order/order_line/window/fit_check/quote/hold/payment/case/case_evidence/asset`. Test DB = SQLite in-memory via `create_all` (only place). Rate limiter disabled in tests; reset per test.
