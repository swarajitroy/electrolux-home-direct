# TASK-8 handoff: create order (FR-006) and reserve capacity (FR-007)

All paths are mounted under `/api/v1`. Errors are `{"detail": "<CODE>"}`. Bearer token from `POST /api/v1/auth/login`.

## Endpoints

POST /api/v1/orders
- Role: customer. Header `Idempotency-Key` required (400 if missing).
- Body: `{"checkout_quote_id": uuid, "payment_id": uuid}`. `payment_id` is the `id` from `POST /api/v1/payments/authorizations`. No prices are accepted.
- 201 `OrderDetail`. Replay with the same key and body returns the stored response; same key with another body gives 409 `IDEMPOTENCY_KEY_REUSED`.
- 404 quote or payment not the caller's; 409 `CONFLICT` quote already consumed, expired, or payment already used; 409 `CAPACITY_UNAVAILABLE` hold no longer live; 422 `VALIDATION_ERROR` amount differs from quote total.
- One transaction: order (`HD-XXXXXXXXXX`, status `created`, `payment_status` from the authorisation), order line (the fit check from the quote is linked), payment attempt linked, quote `consumed`, hold `committed`, booking `held`, audit `order.created`, outbox event `order.created`. If the commit fails the hold is released and an audit row with `reconciliation_required` is written.

POST /api/v1/orders/{order_id}/capacity-reservations
- Roles: customer (owner), care, admin. Header `Idempotency-Key` required. No body.
- 201 `{"order_id", "order_status": "capacity_reserved", "booking": Booking}`.
- 409 `CAPACITY_UNAVAILABLE`: partner refused, or the guarded `remaining_capacity > 0` update matched no row (last slot taken). The booking becomes `failed`; the order stays `created`.
- 503 `PARTNER_TIMEOUT`: same state outcome. 409 `CONFLICT`: order not in `created`. 403 not the owner (crew too).
- Success writes outbox `capacity.reserved`; the worker handler builds the job sheet version and enqueues `job_sheet_delivery`, after which the order becomes `job_sheet_issued`.

GET /api/v1/orders
- Customer sees own orders; crew, care, admin see all. Query `limit` (1-200, default 50), `offset`.
- 200 `{"items": [OrderSummary], "total": n}`, newest first.

GET /api/v1/orders/{order_id}
- Owner, care, crew, admin; another customer 403; unknown 404. 200 `OrderDetail`.

## Shapes
- OrderSummary: `id, reference, status, payment_status, total_minor, currency, created_at`
- OrderDetail: OrderSummary plus `booking` (Booking or null), `services {installation, haul_away}`, `item` (first line), `items[]`, `fit_result {id, result}` or null, `timeline[{kind: "audit"|"event", name, occurred_at}]` in time order, `damage_cases[{id, reference, status}]`
- Booking: `id, status (held|committed|released|failed), window_id, starts_at, ends_at, partner_reference, installation_requested, haul_away_requested`
- Item: `order_line_id, sku, category, price_minor, serial_number`

## Seed orders (customer daniel@homedirect.test, password from `SEED_DEFAULT_PASSWORD`)
| Reference | Order status | Payment status | Booking |
|---|---|---|---|
| HD-SAMPLE-0001 | job_sheet_issued | authorized | committed |
| HD-SAMPLE-0002 | delivered | captured | committed (serial SAMPLE-SN-0002; has seeded damage case) |
| HD-SAMPLE-0003 | delivered, long ago | capture_failed | committed |
| HD-SAMPLE-0004 | dispatched | authorized | committed |
| HD-SAMPLE-0005 | created | authorized | failed (no delivery promise) |

lena sees an empty list; sara.care (care), crew.lead (crew) and admin see all orders.

## Flows
- Create order: writes outbox `order.created` (no handler needed; it shows in the timeline).
- Reserve capacity: outbox `capacity.reserved` -> worker (`python -m app.workers.runner --once`) builds a job sheet version and enqueues `job_sheet_delivery`.
- UI sequence: quote -> payment authorisation -> `POST /orders` -> `POST /orders/{id}/capacity-reservations`.
