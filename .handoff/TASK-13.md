# TASK-13: FR-014 delivered notice, FR-016 policy evaluation

API prefix: /api/v1. All error bodies are `{"detail": ...}`.

## Endpoints

POST /api/v1/damage-cases/{case_id}/evaluations
- Roles: customer (owner of the case's order), care, admin. Crew 403, anonymous 401.
- Body: `{"channel": "web" | "care"}` (extra fields rejected with 422).
- 201 response: `decision_id, case_id, case_reference, case_status, rule_id, rule_version, rule_version_id, input_hash, outcome ("remedy_eligible"|"ineligible"), fee_minor, currency, explanation, channel, decided_at, execution_available (always false)`. No remedy, scheduling or confirmation fields.
- 409 `POLICY_PRECONDITION_FAILED` when the order is not `delivered` or the reason is not `damaged`.
- 500 `INTERNAL_ERROR` on an internal failure; the case becomes `evaluation_failed` and no outcome is guessed.
- Re-evaluating appends a new decision; earlier decisions are never changed.

GET /api/v1/orders/{order_id}/status
- Roles: owning customer, care, crew, admin. Another customer 403, anonymous 401, unknown order 404.
- Response: `order_id, order_reference, order_status, delivered_at (null until delivered), collection ({status: collected|declined|exceptioned|not_requested, label} or null), asset ({asset_id, serial_number, registration_status} or null), payment_status, payment_label ("Payment due"|"Paid"|"Payment problem"), messages [{kind, channel, status, body, sent_at}], needs_attention (bool)`.
- needs_attention is true on a payment problem, failed asset registration, an exceptioned collection, or a failed/retrying message.
- There is no My Appliances endpoint; "Welcome to My Appliances" is message text only.

## Seed data (logins use the seed password; personas daniel, lena, sara.care, crew.lead, admin @homedirect.test)
- HD-CASE-SEED0001 on HD-SAMPLE-0002 (delivered 3 days ago, captured): evaluates `remedy_eligible` (statutory, fee 0).
- HD-CASE-SEED0003 on HD-SAMPLE-0003 (delivered 90 days ago, capture_failed): evaluates `ineligible`.
- HD-SAMPLE-0004 (dispatched): a case there gets 409 POLICY_PRECONDITION_FAILED.
- Status reads: 0002 = Paid with a registered asset; 0003 = Payment problem, needs_attention true; 0004 = Payment due, not delivered.
- Seeder: app/seeds/decisions.py (ORDER 95) adds HD-CASE-SEED0003; idempotent.

## Flows
- Crew delivery evidence -> `delivery.evidence_recorded` outbox event -> CompletionService emits `order.delivered` (order, asset reference, collection status) and queues a `notification_delivery` work item of kind `delivered` -> the worker sends it (consent checked). Copy: "Your appliance was delivered (order X). <collection wording> Welcome to My Appliances." No recycling claim and no crew details. The old direct delivery.evidence_recorded -> notification handler was removed so only one notice is queued.
- Evaluation writes an immutable `policy_decision` row (rule version, input hash of canonical state/reason/market/category/channel, outcome, fee, explanation), an audit row `policy.decision_recorded` (rule, version, input hash, channel, correlation id), a `policy.decision_recorded` outbox event, and sets the case to `evaluated`.
- The locked statutory rule is checked first (period from the rule definition, falling back to STATUTORY_PERIOD_DAYS). The commercial rule is only consulted when the statutory rule does not apply.
