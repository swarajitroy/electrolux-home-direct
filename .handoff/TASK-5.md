# TASK-5 handoff: fit check (FR-003) and damage report (FR-015)

All paths are mounted under `/api/v1`. Errors are `{"detail": ...}`. Send `Authorization: Bearer <token>` from `POST /api/v1/auth/login`.

## Endpoints

POST /api/v1/fit-checks
- Role: customer (anonymous -> 401, other roles -> 403).
- Request FitCheckRequest: `sku` (required), `order_line_id` (optional uuid, must be the caller's line else 403), `method` (`manual`|`photo_assisted`, default `manual`), `cutout_width_mm`, `cutout_height_mm`, `cutout_depth_mm` (numbers > 0), `door_swing_clear` (bool, default true), `ventilation_gap_mm` (optional), `doorway_width_mm` (optional), `has_stairs`, `has_lift` (bool).
- Response 201 FitCheckResponse: `id, sku, order_line_id, method, result (fits|fits_with_kit|does_not_fit), reasons[], measurements{}, created_at`.
- Unknown sku -> 404. `does_not_fit` is still 201: it is advisory and never blocks a purchase. A second check on the same order line updates the stored row.

POST /api/v1/damage-cases
- Roles: customer (owner of the line), care/admin (on behalf of the customer). Header `Idempotency-Key` is required (missing -> 400).
- Request DamageCaseRequest: `order_line_id`, `reason` ("damaged"), optional `description`, `photo_references[]` (references from the upload endpoint), optional `customer_id` (care only).
- Web (customer) needs at least one photo reference, uploaded by the same customer, else 400/403. Care may submit with zero photos (channel `care`).
- Response 201 DamageCaseResponse: `id, reference (HD-CASE-...), order_line_id, order_reference, item_name, case_type, reason, status ("submitted"), channel, photo_count, created_at`.
- Replay with same key and body returns the stored response; same key with a different body -> 409 `IDEMPOTENCY_KEY_REUSED`.
- Flow: one transaction writes the case, evidence rows, an audit row `damage_case.submitted`, an outbox event `damage_case.submitted` and the idempotency record. No policy evaluation happens here (FR-016 is a separate task).

GET /api/v1/damage-cases/{case_id}
- Owner (customer) or care/admin; another customer -> 403; unknown -> 404. Same DamageCaseResponse.

POST /api/v1/evidence/uploads
- Any signed-in user. Multipart field `file`. Allowed types and max size come from `EVIDENCE_ALLOWED_TYPES` / `EVIDENCE_MAX_BYTES` (default image/jpeg, image/png, image/webp, 5 MB); violations -> 400.
- Response 201: `reference` (opaque `ev-...`), `media_type`, `size_bytes`, `sha256`. Bytes are stored on private local disk (`EVIDENCE_STORAGE_DIR`), never in the database.

GET /api/v1/evidence/{reference}/url
- Uploader, owner of the case it is attached to, or care/admin; others -> 403; unknown -> 404.
- Response: `reference`, `url`, `expires_at`. The url points at `GET /api/v1/evidence/{reference}/content?expires=..&signature=..`, valid for `EVIDENCE_URL_TTL_SECONDS` (default 300); an expired or tampered link -> 401.

## Seeds
- `app/seeds/cases.py` (ORDER 90): one submitted care-channel case `HD-CASE-SEED0001` on order `HD-SAMPLE-0002`. No seeder creates that order yet, so it is a no-op until an order seeder does.
- Logins (password `HomeDirect!2026`): daniel@homedirect.test and lena@homedirect.test (customer), sara.care@homedirect.test (care).

## UI notes
- Show the fit result exactly as returned; never disable checkout on `does_not_fit`.
- Upload photos first, then submit the case with the returned references. If upload fails, a care agent can still submit without photos.
