# TASK-6 handoff: checkout quote + slot hold (FR-004), job sheet (FR-008)

API prefix: /api/v1. Errors are `{"detail": "<CODE>"}`.

## Endpoints

POST /api/v1/checkout/quotes   (role: customer; anonymous 401, care/crew/admin 403)

Request (unknown fields, including any price, are rejected with 422):
```json
{"postcode": "HD1 1AA", "sku": "FRIDGE-FF-600", "window_id": "<uuid from /capacity/windows/query>",
 "services": {"installation": true, "haul_away": false}, "fit_check_id": null}
```
Response 201:
```json
{"id": "uuid", "sku": "...", "window_id": "uuid", "services": {"installation": true, "haul_away": false},
 "fit_check_id": null,
 "amounts": {"appliance_minor": 0, "installation_minor": 0, "haul_away_minor": 0, "delivery_fee_minor": 0,
             "total_minor": 0, "currency": "EUR"},
 "guardrail_version": "assortment:v1:xxxxxxxx+price_floor:v1:xxxxxxxx",
 "fee_explanation": {"rule_name": "...", "version": "v1", "text": "..."},
 "status": "quoted", "expires_at": "ISO", "held_until": "ISO", "superseded_quote_ids": []}
```
Errors: 404 NOT_FOUND (unknown window, SKU or fit check), 403 FORBIDDEN (fit check of another customer),
409 CONFLICT (outside assortment, below price floor, out of stock, window does not serve the postcode or size),
409 CAPACITY_UNAVAILABLE (window full, past, or partner refused the hold), 503 PARTNER_TIMEOUT.
"Update price" = call again for the same sku: the earlier `quoted` quote becomes `invalidated`, its hold is released,
and its id is listed in `superseded_quote_ids`. Amounts show in minor units; display them exactly as returned.

GET /api/v1/orders/{order_id}/job-sheet   (any signed-in user; 401 anonymous)

Response 200:
```json
{"order_id": "uuid", "order_reference": "HD-SAMPLE-0001", "order_line_ids": ["uuid"], "order_status": "job_sheet_issued",
 "current_version": 2, "current_status": "sent",
 "versions": [{"id": "uuid", "version": 1, "status": "ready|sent|failed", "created_at": "ISO", "payload": {}}],
 "history": [{"version": 2, "status": "sent", "created_at": "ISO", "changed_fields": ["access", "fit"]}]}
```
- crew, care, admin: `payload` and `history` filled.
- owning customer: versions carry status only (`payload: null`, `history: []`); another customer gets 403; unknown order 404.
- Payload keys: order_reference, job_type, appliance{order_line_id,sku,category}, order_line_ids, window{starts_at,ends_at},
  services{installation,haul_away}, fit{result, cutout_mm{width,height,depth}}, access{doorway_width_mm,has_stairs,has_lift}.
  No customer name, email, phone or address.
There is no customer command endpoint for FR-008.

## Flows
- Quote creates a `checkout_quote` (status quoted), a unique `capacity_hold` (status held, partner reference from the TMS stub),
  an audit row and a `checkout_quote.created` outbox event. Hold lifetime is `QUOTE_HOLD_MINUTES` (default 15).
- Worker (`python -m app.workers.runner --once`): the `hold_expiry` handler (on `checkout_quote.created` and
  `capacity_hold.expiry_check`) releases every due hold at the partner and sets hold and quote to `expired`.
  Quote creation also sweeps due holds first.
- Order creation (the later order task) must call `FulfilmentService.request_job_sheet(order_id, correlation_id)` in its
  transaction (the same call on booking or fit change). The worker handles `job_sheet.requested` by `build_job_sheet`
  (appends a version only when the payload changed and enqueues a `job_sheet_delivery` work item). That handler sends
  to `TmsJobAdapter`: accepted -> `sent` and the order moves created/capacity_reserved -> `job_sheet_issued`;
  rejected (duplicate or malformed) -> `failed`; timeout -> work item retries.

## Seed
- `app/seeds/job_sheets.py` (ORDER 60) does nothing until an order with reference HD-SAMPLE-0001 exists. Then it writes
  v1 (no fit data) and v2 (fits_with_kit, cut-out 600x850x600, doorway 760 mm, no stairs), both `sent`.
- Logins (password from SEED_DEFAULT_PASSWORD): daniel@homedirect.test and lena@homedirect.test (customers),
  sara.care@homedirect.test (care), crew.lead@homedirect.test (crew), admin@homedirect.test.
- Quote demo: postcode HD1 1AA, sku FRIDGE-FF-600, window from POST /api/v1/capacity/windows/query with size_class `large`.
