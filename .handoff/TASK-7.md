# TASK-7 handoff: authorise payment (FR-005), capture payment (FR-011), sandbox PSP

API prefix: `/api/v1`. Errors are `{"detail": ...}`.

## Endpoints

POST /api/v1/payments/authorizations
- Role: customer. Header `Idempotency-Key` required (400 without it).
- Body: `{checkout_quote_id: uuid, payment_token: string, amount_minor: int >= 1, currency: string}`. Extra fields are rejected (422), so card numbers cannot be sent.
- 201 `{id, status: "authorized", provider_reference, amount_minor, currency, capture_event}`. `id` is the payment id.
- 422 amount or currency differs from the quote. 404 quote missing or not the caller's. 409 `CONFLICT` quote expired/not `quoted`.
- 409 `PAYMENT_AUTHORIZATION_FAILED`: declined; a `payment_attempt` with `authorization_failed` is stored; retry with a new key and a new token.
- 503 `PARTNER_TIMEOUT`: provider outcome unknown. Never a confirmation, nothing is stored. Retry with the SAME `Idempotency-Key`: the service reads `get_status` first and returns 201 if the provider did authorise.
- Same key + same body replays the stored response. Same key + different body: 409 `IDEMPOTENCY_KEY_REUSED`.

POST /api/v1/payments/{payment_id}/capture
- Roles: `system` and `admin` only (server-side trigger). Crew, customer, care get 403. The browser never calls it.
- Optional body `{event: "dispatch" | "delivery"}`; it must equal the configured `CAPTURE_EVENT` (default `delivery`), otherwise 409.
- 200 PaymentResponse. Idempotent: an already captured payment returns `captured` with no second provider call. `capture_failed` can be retried. Timeout: 503 `PARTNER_TIMEOUT`, state stays `capture_pending`.

GET /api/v1/sandbox/psp/hosted-fields
- HTML page (not JSON), optional query `origin` (must be in `CORS_ORIGINS`, else the first allowed origin is used). Meant for an iframe.

POST /api/v1/sandbox/psp/tokens
- Body `{test_card: "<test number>"}`. 201 `{token, outcome}`. Non-test numbers: 422.

GET /api/v1/sandbox/psp/terms
- HTML demo payment terms page. All links stay inside the app.

The three sandbox routes are mounted only when `ENVIRONMENT` is not production-like (404 otherwise). Hosted-fields sets its own CSP `frame-ancestors` (the `CORS_ORIGINS` list); the security middleware leaves it and omits `X-Frame-Options` on that path.

## Test tokens and cards

Fixed tokens, usable directly as `payment_token`: `tok_test_approve`, `tok_test_decline`, `tok_test_timeout` (no record, unknown), `tok_test_ambiguous` (provider records the authorisation, then times out), `tok_test_capture_fail` (authorises, capture is refused).

Test cards (POST tokens, or choose them in the hosted page): 4242424242424242 approve, 4000000000000002 decline, 4000000000000044 timeout, 4000000000000077 ambiguous, 4000000000000341 capture fails. The issued token is `tok_test_<outcome>_<8 hex>`. The number is discarded immediately.

## postMessage contract

The hosted-fields page, after the shopper submits, calls `window.parent.postMessage({type: "psp.token", token: "<token>"}, <parent origin>)`. Parent origin is the validated `origin` query value or the first `CORS_ORIGINS` entry. The parent must check `event.origin` equals the API origin and `event.data.type === "psp.token"`, then send `token` as `payment_token`. Only success is posted; failures show inline in the frame.

## Flows

1. Quote (TASK-6) -> iframe hosted-fields -> token -> `POST /payments/authorizations` with `Idempotency-Key`, the quote id and the quote's exact `total_minor` / currency -> `payment_attempt` `authorized` + audit row. No order is created here.
2. Order creation (later task) must link the payment: `PaymentService.attach_order(payment_id, order_id)` (sets `order_id`, mirrors status into `orders.payment_status`).
3. Capture: the dispatch (TASK-10) or delivery (TASK-11) code calls `PaymentCaptureTrigger(db, psp).request_capture_for_event(order_id, "dispatch"|"delivery")` in its transaction (`psp` from `app.routers.payments.get_psp_adapter()`). Only the configured event is accepted; the attempt moves to `capture_pending` and a `payment.capture_requested` outbox event is written. The worker handler queues a `payment_capture` work item, which captures: `captured` (+ `payment.captured` event, `orders.payment_status` updated) or `capture_failed`.
4. Registered in `app/workers/registry.py` via `app/workers/handlers/payment_capture.py`.

## Notes

- `payment_attempt` has no quote column; `provider_reference` is `PSP-` + a hash of customer, quote and key, so retries find the same row.
- The PSP adapter is the sandbox stub in every environment today (`get_psp_adapter`), as no real provider exists in this build.
- No seed rows, and no seeded `system` user: tests create one. A frontend never needs it.
