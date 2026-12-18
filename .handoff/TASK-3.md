# TASK-3 handoff: FR-001 postcode eligibility, FR-002 earliest slots

Both endpoints are anonymous. Neither writes anything except audit rows. Errors have the form `{"detail": "<CODE>"}`.

## Endpoints

POST /api/v1/catalogue/eligibility

Request: `{postcode (3-12 chars), market, dimensions?: {width|height|depth: mm}, filter?: "all"|"fits_space"|"compact"}`. `market` should be the value from `GET /api/v1/config/public`.

Response 200:
`{offers: [{sku, name, model_reference, category, size_class, attributes, price_minor, currency, fits_space, earliest_window: {id, starts_at, ends_at} | null}], guardrail_version, filter_counts: {all, fits_space, compact}, hidden_count}`

- `filter_counts` are computed before `filter` is applied.
- `fits_space` is false for every offer when no `dimensions` are sent.
- `earliest_window: null` means "No delivery window is available".
- `hidden_count` is the number of offers suppressed because the price is below the approved floor or has no floor. Each suppression writes a warning audit row.
- Out-of-stock SKUs are simply absent.
- An unknown postcode or market returns empty offers with zero counts.
- 422 for a bad postcode. 503 `PARTNER_TIMEOUT` when PIM, ERP or TMS times out twice or returns malformed data.

POST /api/v1/capacity/windows/query

Request: `{postcode, size_class, services?: ["delivery"|"installation"|"haul_away"], limit?: 1-50 (default 10)}`

Response 200: `{windows: [{id, starts_at, ends_at}], message: string | null}`

- Windows are earliest first. Windows with remaining capacity 0 or a start in the past are excluded.
- With no windows, `windows` is `[]` and `message` is "No delivery window is available".
- 503 `PARTNER_TIMEOUT` on a partner timeout (2 s per attempt, 1 retry).

## Seed data

Seeders run in this order: personas (10), config_rules (20), capacity (40). Re-running changes nothing.

- Covered postcode: `HD1 1AA` (zone `ZONE-HD1`). Uncovered postcode: `ZZ9 9ZZ`.
- Market and currency come from Settings. The seeded market is `MARKET`, default `SAMPLE`.
- Windows for size classes `large` and `compact`: tomorrow 10-12 and 14-16, and the day after 10-12. Capacity is 5 each.
- `built_under` has no windows, so the dishwasher offer has `earliest_window: null`.
- SKUs (price = floor, in minor units):

| SKU | Category | Size class | Price |
|---|---|---|---|
| FRIDGE-FF-600 | fridge_freezer | large | 129900 |
| WASH-8KG-A | washing_machine | large | 74900 |
| DISH-BU-60 | dishwasher | built_under | 59900 |
| FRIDGE-CMP-50 | fridge | compact | 32900 |
| DRY-HP-8 | tumble_dryer | large | 69900 |

- Compact is `attributes.compact == true`; only FRIDGE-CMP-50 has it.
- Cut-out needs in mm (width x height x depth):

| SKU | Width | Height | Depth |
|---|---|---|---|
| FRIDGE-FF-600 | 600 | 1850 | 640 |
| WASH-8KG-A | 600 | 850 | 600 |
| DISH-BU-60 | 600 | 820 | 570 |
| FRIDGE-CMP-50 | 500 | 850 | 540 |
| DRY-HP-8 | 600 | 850 | 640 |

- All five approved config keys are seeded at version v1. The statutory damaged-on-delivery rule is locked and has `legal_approved_at` and a hash. The commercial rule is unlocked.
- Sample fees in the commercial_rule config, in minor units: delivery 2900, installation 4900, haul-away 0.
- `ApprovedConfigurationService.preflight_problems(market)` and `.assert_activatable(market)` enforce the five-key activation check.

## Adapters

`PimAdapter`, `ErpAvailabilityAdapter` and `TmsCapacityAdapter` are protocols in `app/adapters/`. Stubs are in `app/adapters/stubs/` and accept `mode="ok"|"timeout"|"malformed"`. Routers get them through `get_pim_adapter`, `get_erp_adapter` and `get_tms_adapter`, so tests can override them with `app.dependency_overrides`.
