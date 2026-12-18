# TASK-11 handoff: proof of delivery (FR-013) and ETA notifications (FR-012)

API prefix: /api/v1. Roles: crew writes evidence; care, crew, admin and the owning customer read it.

## Endpoints

POST /api/v1/orders/{order_id}/delivery-evidence  (role crew only; others 403, anonymous 401)
- Request: `{"photo_references": ["ev-..."], "signature_reference": "ev-...", "haul_away_status": "collected|declined|exceptioned|not_requested", "haul_away_reason": "required when exceptioned"}`
- References come from `POST /api/v1/evidence/uploads` (the same upload the damage report uses).
- 201: `{order_id, order_reference, order_status: "delivered", evidence_id, photo_count, signature_captured, haul_away_status, capture_requested, delivery_exception, idempotent_replay}`
- 409 `EVIDENCE_INCOMPLETE`: `{"detail": {"code": "EVIDENCE_INCOMPLETE", "missing": ["photos", "signature", "haul_away_status", "haul_away_reason"]}}`. `missing` lists only what is absent or unknown to storage, in that order. The order stays `dispatched` and nothing is written.
- 409 `CONFLICT`: order is not `dispatched` (and has no evidence yet). 404: unknown order.
- A second submit on a delivered order returns 201 with `idempotent_replay: true` and writes nothing.

GET /api/v1/orders/{order_id}/evidence  (care, crew, admin, owning customer; other customer 403, anonymous 401)
- 200: `{order_id, order_reference, order_status, dispatch_serial_status, serial_number, photo_count, signature_captured, haul_away_status, evidence_complete, occurred_at}`
- `dispatch_serial_status`: `not_scanned`, `scanned`, or `scanned:<asset registration status>`. Before evidence exists: photo_count 0, signature_captured false, haul_away_status null, evidence_complete false.

## Flows
- Evidence success: evidence row stored, order dispatched -> delivered, audit row, outbox `delivery.evidence_recorded`, work item `evidence_processing`. If the approved capture event (`CAPTURE_EVENT`, default `delivery`) is `delivery`, payment moves to `capture_pending` and `payment.capture_requested` is published (`capture_requested: true`). The crew has no capture control.
- Haul-away `exceptioned` also writes a warning audit row and outbox `delivery_exception` with `correction_path: "care_review"`.
- Notifications (no endpoint): worker handlers turn outbox events into `notification_delivery` work items: `capacity.reserved` -> reminder, `order.dispatched` -> eta, `delivery.delayed` -> delayed, `delivery.evidence_recorded` -> delivered. Consent is checked first (withdrawn / not_found -> status `suppressed`, nothing sent). Transient failure -> `retryable_failure` (queue retries, dead-letters after WORK_MAX_ATTEMPTS, delivery then `failed`); terminal -> `failed`. Message bodies hold the order reference and window only. Rows are in `notification_delivery` with new columns `kind` (reminder|eta|delayed|delivered) and `body` (migration 0002) for the status read in TASK-13.
- Stub triggers: an order reference ending `-MSGTRANSIENT` or `-MSGTERMINAL` makes the messaging stub fail.

## Seed (python -m app.seed, idempotent)
- Crew login: crew.lead@homedirect.test (password: SEED_DEFAULT_PASSWORD). Care: sara.care@homedirect.test. Customer: daniel@homedirect.test.
- HD-SAMPLE-0001: job_sheet_issued (full flow: scan, then evidence). Has reminder and ETA notifications.
- HD-SAMPLE-0004: dispatched, no evidence (awaiting evidence).
- HD-SAMPLE-0002: delivered with complete evidence (2 photos, signature, collected) and reminder and ETA notifications.
