# TASK-10 handoff: dispatch scan (FR-009) and asset registration (FR-010)

Base: `/api/v1`. Errors are `{"detail": ...}`.

## POST /api/v1/orders/{order_id}/dispatch-scans
Role `crew` only (others 403, anonymous 401). Unknown order 404.
Request: `{"serial_number": "SAMPLE-SN-4471", "order_line_id": "<uuid, optional>"}` (default: first line).
Response 201 `DispatchResponse`:
`{order_id, order_reference, order_status:"dispatched", order_line_id, serial_number, asset_id, asset_registration_status:"registration_pending", capture_requested, idempotent_replay}`.
- Bad serial format (must match `SAMPLE-SN-[A-Z0-9]{4,12}`): 422.
- `409 {"detail":"SERIAL_MISMATCH"}`: serial already on another line, serial belongs to another order, or line already has a different serial. No state change; a `security` audit row is written.
- Order not in `job_sheet_issued`: 409 `CONFLICT`.
- Same serial on the same line again: 201 with `idempotent_replay:true`, nothing new written.
Flow: sets `order_line.serial_number`, order `job_sheet_issued -> dispatched`, creates `asset` (`registration_pending`), audit, `order.dispatched` outbox event, `asset_registration` work item; when `CAPTURE_EVENT=dispatch` it also queues payment capture (`capture_requested:true`).

## GET /api/v1/orders/{order_id}/asset
Roles customer (owner only, others 403), care, crew, admin. 404 when the order has no asset.
Response 200: `{asset:{id, serial_number, product_sku, registration_source:"Home Direct order", registration_status, customer_reference, order_reference}, service_reference:{status:"found"|"absent"|"unavailable", code}}`.
Codes: `SERVICE_REFERENCE_FOUND`, `SERVICE_REFERENCE_ABSENT`, `SERVICE_MANAGEMENT_UNAVAILABLE`. Service-management failures (timeout, down, rejected, protocol error; max 2 attempts) always return HTTP 200 with `unavailable`.
`registration_status` is `registration_pending`, `registered` or `registration_failed` (a failure also writes a critical audit alert).

## Seed (crew.lead@homedirect.test, sara.care@homedirect.test, daniel@homedirect.test; password from SEED_DEFAULT_PASSWORD)
- HD-SAMPLE-0001 (`job_sheet_issued`): crew scans `SAMPLE-SN-4471` to dispatch it.
- HD-SAMPLE-0002: asset `SAMPLE-SN-4402`, registered; service reference found.
- HD-SAMPLE-0004: asset `SAMPLE-SN-4403`, registration_pending; service reference absent.
- Stub markers: serial ending `FAIL` fails registration; ending `TOUT` times out. Order references containing `-SMTIMEOUT`, `-SMDOWN`, `-SMREJECT`, `-SMPROTO` drive service-management failures.
