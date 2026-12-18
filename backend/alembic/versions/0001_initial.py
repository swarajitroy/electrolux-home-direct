"""Initial schema: every LLD Appendix C table plus app_user (R1 delivery scope only).

Revision ID: 0001
Revises:

Deviations from the LLD Appendix C DDL (all recorded here and in .handoff/TASK-1.md):
- Ids are portable ``Uuid`` (LLD maps TEXT UUIDs to Uuid); timestamps are tz-aware UTC DateTime;
  JSON columns are JSON with a PostgreSQL JSONB variant; 0/1 integer flags are Boolean.
- ``app_user`` (integer autoincrement id) is added. Every ``customer_id`` is an integer FK to
  ``app_user.id`` and ``session.user_id`` / ``data_rights_request.customer_id`` likewise.
- ``fit_check.order_line_id`` is NULLABLE (fit happens before an order line exists; linked at order
  creation) and ``fit_check`` gains ``sku`` and ``customer_id``.
- ``orders`` and ``post_purchase_case`` gain a unique human ``reference`` (HD-SAMPLE-0001, HD-CASE-...).
- ``asset`` DDL is taken from LLD Appendix C (line "CREATE TABLE asset") with integer customer_id.
- ``notification_delivery`` is otherwise unchanged. ``audit_log.actor_id`` / ``idempotency_record.actor_id``
  stay strings (may hold non-user actors such as ``system``).
- Extra indexes cover every FK not already the leading column of an index/unique constraint.
- No deferred-feature (FR-017..FR-041) tables exist.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('app_user',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('email', sa.String(length=320), nullable=False),
    sa.Column('hashed_password', sa.String(length=255), nullable=False),
    sa.Column('role', sa.String(length=16), nullable=False),
    sa.Column('display_name', sa.String(length=200), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('consent_marketing', sa.Boolean(), nullable=False),
    sa.Column('consent_messages', sa.Boolean(), nullable=False),
    sa.Column('consent_recorded_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('consent_version', sa.String(length=32), nullable=True),
    sa.Column('anonymised_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('retention_days', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("role IN ('customer', 'care', 'crew', 'admin', 'system')", name=op.f('ck_app_user_role_enum')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_app_user'))
    )
    with op.batch_alter_table('app_user', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_app_user_email'), ['email'], unique=True)
        batch_op.create_index(batch_op.f('ix_app_user_role'), ['role'], unique=False)

    op.create_table('audit_log',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('actor_id', sa.String(length=64), nullable=True),
    sa.Column('actor_role', sa.String(length=16), nullable=True),
    sa.Column('severity', sa.String(length=16), nullable=False),
    sa.Column('action', sa.String(length=100), nullable=False),
    sa.Column('entity_type', sa.String(length=64), nullable=False),
    sa.Column('entity_id', sa.String(length=64), nullable=False),
    sa.Column('outcome', sa.String(length=32), nullable=False),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('details_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("severity IN ('info', 'warning', 'security', 'critical')", name=op.f('ck_audit_log_severity_enum')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_log'))
    )
    with op.batch_alter_table('audit_log', schema=None) as batch_op:
        batch_op.create_index('ix_audit_actor', ['actor_id'], unique=False)
        batch_op.create_index('ix_audit_entity_occurred', ['entity_type', 'entity_id', 'occurred_at'], unique=False)

    op.create_table('capacity_window',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('postcode_zone', sa.String(length=32), nullable=False),
    sa.Column('size_class', sa.String(length=32), nullable=False),
    sa.Column('starts_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('ends_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('remaining_capacity', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint('remaining_capacity >= 0', name=op.f('ck_capacity_window_remaining_nonneg')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_capacity_window'))
    )
    with op.batch_alter_table('capacity_window', schema=None) as batch_op:
        batch_op.create_index('ix_capacity_window_lookup', ['postcode_zone', 'size_class', 'starts_at', 'remaining_capacity'], unique=False)

    op.create_table('idempotency_record',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('actor_id', sa.String(length=64), nullable=False),
    sa.Column('endpoint', sa.String(length=200), nullable=False),
    sa.Column('idempotency_key', sa.String(length=128), nullable=False),
    sa.Column('request_hash', sa.String(length=64), nullable=False),
    sa.Column('response_status', sa.Integer(), nullable=False),
    sa.Column('response_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_idempotency_record')),
    sa.UniqueConstraint('actor_id', 'endpoint', 'idempotency_key', name='uq_idempotency_record_actor_endpoint_key')
    )
    with op.batch_alter_table('idempotency_record', schema=None) as batch_op:
        batch_op.create_index('ix_idempotency_record_expiry', ['expires_at'], unique=False)

    op.create_table('outbox_event',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('aggregate_type', sa.String(length=64), nullable=False),
    sa.Column('aggregate_id', sa.String(length=64), nullable=False),
    sa.Column('event_type', sa.String(length=64), nullable=False),
    sa.Column('schema_version', sa.String(length=16), nullable=False),
    sa.Column('payload_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('lease_expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('ready', 'leased', 'dispatched', 'dead_letter')", name=op.f('ck_outbox_event_status_enum')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_outbox_event'))
    )
    with op.batch_alter_table('outbox_event', schema=None) as batch_op:
        batch_op.create_index('ix_outbox_aggregate', ['aggregate_type', 'aggregate_id'], unique=False)
        batch_op.create_index('ix_outbox_status_occurred', ['status', 'occurred_at'], unique=False)

    op.create_table('policy_rule_version',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('rule_id', sa.String(length=64), nullable=False),
    sa.Column('version', sa.String(length=32), nullable=False),
    sa.Column('is_locked', sa.Boolean(), nullable=False),
    sa.Column('precedence', sa.Integer(), nullable=False),
    sa.Column('definition_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('rule_hash', sa.String(length=128), nullable=False),
    sa.Column('legal_approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('effective_from', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint('NOT is_locked OR legal_approved_at IS NOT NULL', name=op.f('ck_policy_rule_version_locked_needs_approval')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_policy_rule_version')),
    sa.UniqueConstraint('rule_id', 'version', name='uq_policy_rule_version_rule_version')
    )
    with op.batch_alter_table('policy_rule_version', schema=None) as batch_op:
        batch_op.create_index('ix_policy_rule_effective', ['effective_from', 'precedence'], unique=False)

    op.create_table('processed_partner_event',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('partner_name', sa.String(length=64), nullable=False),
    sa.Column('partner_event_id', sa.String(length=128), nullable=False),
    sa.Column('aggregate_type', sa.String(length=64), nullable=False),
    sa.Column('aggregate_id', sa.String(length=64), nullable=False),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('received_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('signature_verified', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_processed_partner_event')),
    sa.UniqueConstraint('partner_name', 'partner_event_id', name='uq_processed_partner_event_partner_event')
    )
    with op.batch_alter_table('processed_partner_event', schema=None) as batch_op:
        batch_op.create_index('ix_processed_partner_event_aggregate', ['aggregate_type', 'aggregate_id', 'received_at'], unique=False)

    op.create_table('work_item',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('work_type', sa.String(length=32), nullable=False),
    sa.Column('payload_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('status', sa.String(length=24), nullable=False),
    sa.Column('attempt_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('lease_expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('ready', 'leased', 'succeeded', 'retryable_failure', 'dead_letter')", name=op.f('ck_work_item_status_enum')),
    sa.CheckConstraint("work_type IN ('outbox_dispatch', 'job_sheet_delivery', 'asset_registration', 'payment_capture', 'notification_delivery', 'evidence_processing', 'capacity_file_ingestion')", name=op.f('ck_work_item_type_enum')),
    sa.CheckConstraint('attempt_count >= 0', name=op.f('ck_work_item_attempt_nonneg')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_work_item'))
    )
    with op.batch_alter_table('work_item', schema=None) as batch_op:
        batch_op.create_index('ix_work_item_status_created', ['status', 'created_at'], unique=False)

    op.create_table('approved_policy_configuration',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('market', sa.String(length=32), nullable=False),
    sa.Column('config_key', sa.String(length=32), nullable=False),
    sa.Column('version', sa.String(length=32), nullable=False),
    sa.Column('approval_status', sa.String(length=16), nullable=False),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('approved_by', sa.String(length=200), nullable=False),
    sa.Column('rule_version_id', sa.Uuid(), nullable=True),
    sa.Column('value_hash', sa.String(length=128), nullable=False),
    sa.Column('value_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('effective_from', sa.DateTime(timezone=True), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("approval_status = 'approved'", name=op.f('ck_approved_policy_configuration_status_approved')),
    sa.CheckConstraint("config_key IN ('statutory_rule', 'commercial_rule', 'price_floor', 'assortment', 'capture_event')", name=op.f('ck_approved_policy_configuration_key_enum')),
    sa.ForeignKeyConstraint(['rule_version_id'], ['policy_rule_version.id'], name=op.f('fk_approved_policy_configuration_rule_version_id_policy_rule_version')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_approved_policy_configuration')),
    sa.UniqueConstraint('market', 'config_key', 'version', name='uq_approved_policy_configuration_key_version')
    )
    with op.batch_alter_table('approved_policy_configuration', schema=None) as batch_op:
        batch_op.create_index('ix_approved_policy_configuration_activation', ['market', 'config_key', 'active', 'effective_from'], unique=False)
        batch_op.create_index('ix_approved_policy_configuration_rule', ['rule_version_id'], unique=False)

    op.create_table('checkout_quote',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('market', sa.String(length=32), nullable=False),
    sa.Column('sku', sa.String(length=64), nullable=False),
    sa.Column('window_id', sa.Uuid(), nullable=False),
    sa.Column('services_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('subtotal_minor', sa.Integer(), nullable=False),
    sa.Column('total_minor', sa.Integer(), nullable=False),
    sa.Column('currency', sa.String(length=8), nullable=False),
    sa.Column('price_floor_minor', sa.Integer(), nullable=False),
    sa.Column('guardrail_version', sa.String(length=64), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('quoted', 'consumed', 'expired', 'invalidated')", name=op.f('ck_checkout_quote_status_enum')),
    sa.CheckConstraint('price_floor_minor >= 0', name=op.f('ck_checkout_quote_floor_nonneg')),
    sa.CheckConstraint('subtotal_minor >= 0', name=op.f('ck_checkout_quote_subtotal_nonneg')),
    sa.CheckConstraint('total_minor >= 0', name=op.f('ck_checkout_quote_total_nonneg')),
    sa.ForeignKeyConstraint(['customer_id'], ['app_user.id'], name=op.f('fk_checkout_quote_customer_id_app_user')),
    sa.ForeignKeyConstraint(['window_id'], ['capacity_window.id'], name=op.f('fk_checkout_quote_window_id_capacity_window')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_checkout_quote'))
    )
    with op.batch_alter_table('checkout_quote', schema=None) as batch_op:
        batch_op.create_index('ix_checkout_quote_customer_expiry', ['customer_id', 'status', 'expires_at'], unique=False)
        batch_op.create_index('ix_checkout_quote_window', ['window_id', 'status'], unique=False)

    op.create_table('data_rights_request',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('request_type', sa.String(length=16), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('due_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("request_type IN ('access', 'correction', 'export', 'deletion')", name=op.f('ck_data_rights_request_type_enum')),
    sa.CheckConstraint("status IN ('submitted', 'in_progress', 'completed', 'rejected')", name=op.f('ck_data_rights_request_status_enum')),
    sa.ForeignKeyConstraint(['customer_id'], ['app_user.id'], name=op.f('fk_data_rights_request_customer_id_app_user')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_data_rights_request'))
    )
    with op.batch_alter_table('data_rights_request', schema=None) as batch_op:
        batch_op.create_index('ix_data_rights_customer', ['customer_id'], unique=False)
        batch_op.create_index('ix_data_rights_due', ['status', 'due_at'], unique=False)

    op.create_table('orders',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('reference', sa.String(length=32), nullable=False),
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('market', sa.String(length=32), nullable=False),
    sa.Column('total_minor', sa.Integer(), nullable=False),
    sa.Column('currency', sa.String(length=8), nullable=False),
    sa.Column('payment_status', sa.String(length=32), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('draft', 'authorized', 'created', 'capacity_reserved', 'job_sheet_issued', 'dispatched', 'delivered', 'delivery_exception')", name=op.f('ck_orders_status_enum')),
    sa.CheckConstraint('total_minor >= 0', name=op.f('ck_orders_total_nonneg')),
    sa.ForeignKeyConstraint(['customer_id'], ['app_user.id'], name=op.f('fk_orders_customer_id_app_user')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_orders')),
    sa.UniqueConstraint('reference', name=op.f('uq_orders_reference'))
    )
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.create_index('ix_orders_customer_status', ['customer_id', 'status'], unique=False)

    op.create_table('session',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('issued_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('last_activity_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['app_user.id'], name=op.f('fk_session_user_id_app_user')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_session')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_session_token_hash'))
    )
    with op.batch_alter_table('session', schema=None) as batch_op:
        batch_op.create_index('ix_session_user_expiry', ['user_id', 'expires_at'], unique=False)

    op.create_table('capacity_hold',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('checkout_quote_id', sa.Uuid(), nullable=False),
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('window_id', sa.Uuid(), nullable=False),
    sa.Column('partner_reference', sa.String(length=128), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('held', 'committed', 'released', 'expired', 'failed')", name=op.f('ck_capacity_hold_status_enum')),
    sa.ForeignKeyConstraint(['checkout_quote_id'], ['checkout_quote.id'], name=op.f('fk_capacity_hold_checkout_quote_id_checkout_quote')),
    sa.ForeignKeyConstraint(['customer_id'], ['app_user.id'], name=op.f('fk_capacity_hold_customer_id_app_user')),
    sa.ForeignKeyConstraint(['window_id'], ['capacity_window.id'], name=op.f('fk_capacity_hold_window_id_capacity_window')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_capacity_hold')),
    sa.UniqueConstraint('checkout_quote_id', name=op.f('uq_capacity_hold_checkout_quote_id')),
    sa.UniqueConstraint('partner_reference', name=op.f('uq_capacity_hold_partner_reference'))
    )
    with op.batch_alter_table('capacity_hold', schema=None) as batch_op:
        batch_op.create_index('ix_capacity_hold_customer', ['customer_id'], unique=False)
        batch_op.create_index('ix_capacity_hold_window_status_expiry', ['window_id', 'status', 'expires_at'], unique=False)

    op.create_table('delivery_booking',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('order_id', sa.Uuid(), nullable=False),
    sa.Column('window_id', sa.Uuid(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('partner_reference', sa.String(length=128), nullable=True),
    sa.Column('installation_requested', sa.Boolean(), nullable=False),
    sa.Column('haul_away_requested', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('held', 'committed', 'released', 'failed')", name=op.f('ck_delivery_booking_status_enum')),
    sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_delivery_booking_order_id_orders')),
    sa.ForeignKeyConstraint(['window_id'], ['capacity_window.id'], name=op.f('fk_delivery_booking_window_id_capacity_window')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_delivery_booking')),
    sa.UniqueConstraint('order_id', 'window_id', name='uq_delivery_booking_order_window')
    )
    with op.batch_alter_table('delivery_booking', schema=None) as batch_op:
        batch_op.create_index('ix_delivery_booking_window', ['window_id', 'status'], unique=False)

    op.create_table('fulfilment_evidence',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('order_id', sa.Uuid(), nullable=False),
    sa.Column('photo_references_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('signature_reference', sa.String(length=255), nullable=False),
    sa.Column('collection_status', sa.String(length=16), nullable=False),
    sa.Column('occurred_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("collection_status IN ('collected', 'declined', 'exceptioned', 'not_requested')", name=op.f('ck_fulfilment_evidence_collection_enum')),
    sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_fulfilment_evidence_order_id_orders')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fulfilment_evidence'))
    )
    with op.batch_alter_table('fulfilment_evidence', schema=None) as batch_op:
        batch_op.create_index('ix_fulfilment_evidence_order', ['order_id', 'occurred_at'], unique=False)

    op.create_table('job_sheet_version',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('order_id', sa.Uuid(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('payload_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("status IN ('ready', 'sent', 'failed')", name=op.f('ck_job_sheet_version_status_enum')),
    sa.CheckConstraint('version > 0', name=op.f('ck_job_sheet_version_version_positive')),
    sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_job_sheet_version_order_id_orders')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_job_sheet_version')),
    sa.UniqueConstraint('order_id', 'version', name='uq_job_sheet_version_order_version')
    )
    op.create_table('notification_delivery',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('order_id', sa.Uuid(), nullable=False),
    sa.Column('work_item_id', sa.Uuid(), nullable=True),
    sa.Column('channel', sa.String(length=16), nullable=False),
    sa.Column('consent_decision', sa.String(length=16), nullable=False),
    sa.Column('provider_name', sa.String(length=64), nullable=True),
    sa.Column('provider_reference', sa.String(length=128), nullable=True),
    sa.Column('status', sa.String(length=24), nullable=False),
    sa.Column('attempt_count', sa.Integer(), server_default='0', nullable=False),
    sa.Column('error_code', sa.String(length=64), nullable=True),
    sa.Column('correlation_id', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("channel IN ('sms', 'email', 'push')", name=op.f('ck_notification_delivery_channel_enum')),
    sa.CheckConstraint("consent_decision IN ('granted', 'withdrawn', 'not_found')", name=op.f('ck_notification_delivery_consent_enum')),
    sa.CheckConstraint("status IN ('pending', 'sent', 'suppressed', 'retryable_failure', 'failed')", name=op.f('ck_notification_delivery_status_enum')),
    sa.CheckConstraint('attempt_count >= 0', name=op.f('ck_notification_delivery_attempt_nonneg')),
    sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_notification_delivery_order_id_orders')),
    sa.ForeignKeyConstraint(['work_item_id'], ['work_item.id'], name=op.f('fk_notification_delivery_work_item_id_work_item')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_notification_delivery'))
    )
    with op.batch_alter_table('notification_delivery', schema=None) as batch_op:
        batch_op.create_index('ix_notification_delivery_correlation', ['correlation_id'], unique=False)
        batch_op.create_index('ix_notification_delivery_order_status', ['order_id', 'status', 'created_at'], unique=False)
        batch_op.create_index('ix_notification_delivery_work_item', ['work_item_id'], unique=False)

    op.create_table('order_line',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('order_id', sa.Uuid(), nullable=False),
    sa.Column('sku', sa.String(length=64), nullable=False),
    sa.Column('category', sa.String(length=64), nullable=False),
    sa.Column('price_minor', sa.Integer(), nullable=False),
    sa.Column('serial_number', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint('price_minor >= 0', name=op.f('ck_order_line_price_nonneg')),
    sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_order_line_order_id_orders')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_order_line')),
    sa.UniqueConstraint('serial_number', name=op.f('uq_order_line_serial_number'))
    )
    with op.batch_alter_table('order_line', schema=None) as batch_op:
        batch_op.create_index('ix_order_line_order', ['order_id'], unique=False)

    op.create_table('payment_attempt',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('order_id', sa.Uuid(), nullable=True),
    sa.Column('provider_reference', sa.String(length=128), nullable=False),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('amount_minor', sa.Integer(), nullable=False),
    sa.Column('currency', sa.String(length=8), nullable=False),
    sa.Column('capture_event', sa.String(length=16), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("capture_event IS NULL OR capture_event IN ('dispatch', 'delivery')", name=op.f('ck_payment_attempt_capture_event_enum')),
    sa.CheckConstraint("status IN ('authorized', 'capture_pending', 'captured', 'capture_failed', 'authorization_failed')", name=op.f('ck_payment_attempt_status_enum')),
    sa.CheckConstraint('amount_minor > 0', name=op.f('ck_payment_attempt_amount_positive')),
    sa.ForeignKeyConstraint(['order_id'], ['orders.id'], name=op.f('fk_payment_attempt_order_id_orders')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_payment_attempt')),
    sa.UniqueConstraint('provider_reference', name=op.f('uq_payment_attempt_provider_reference'))
    )
    with op.batch_alter_table('payment_attempt', schema=None) as batch_op:
        batch_op.create_index('ix_payment_attempt_order', ['order_id', 'status'], unique=False)

    op.create_table('asset',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('order_line_id', sa.Uuid(), nullable=False),
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('serial_number', sa.String(length=64), nullable=False),
    sa.Column('product_sku', sa.String(length=64), nullable=False),
    sa.Column('registration_source', sa.String(length=16), nullable=False),
    sa.Column('registration_status', sa.String(length=32), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("registration_source = 'd2c'", name=op.f('ck_asset_source_d2c')),
    sa.CheckConstraint("registration_status IN ('registration_pending', 'registered', 'registration_failed')", name=op.f('ck_asset_status_enum')),
    sa.ForeignKeyConstraint(['customer_id'], ['app_user.id'], name=op.f('fk_asset_customer_id_app_user')),
    sa.ForeignKeyConstraint(['order_line_id'], ['order_line.id'], name=op.f('fk_asset_order_line_id_order_line')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_asset')),
    sa.UniqueConstraint('order_line_id', name=op.f('uq_asset_order_line_id')),
    sa.UniqueConstraint('serial_number', name=op.f('uq_asset_serial_number'))
    )
    with op.batch_alter_table('asset', schema=None) as batch_op:
        batch_op.create_index('ix_asset_customer', ['customer_id'], unique=False)

    op.create_table('fit_check',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('order_line_id', sa.Uuid(), nullable=True),
    sa.Column('sku', sa.String(length=64), nullable=False),
    sa.Column('customer_id', sa.Integer(), nullable=False),
    sa.Column('method', sa.String(length=32), nullable=False),
    sa.Column('measurements_json', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=False),
    sa.Column('result', sa.String(length=32), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("method IN ('manual', 'photo_assisted')", name=op.f('ck_fit_check_method_enum')),
    sa.CheckConstraint("result IN ('fits', 'fits_with_kit', 'does_not_fit')", name=op.f('ck_fit_check_result_enum')),
    sa.ForeignKeyConstraint(['customer_id'], ['app_user.id'], name=op.f('fk_fit_check_customer_id_app_user')),
    sa.ForeignKeyConstraint(['order_line_id'], ['order_line.id'], name=op.f('fk_fit_check_order_line_id_order_line')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_fit_check')),
    sa.UniqueConstraint('order_line_id', name=op.f('uq_fit_check_order_line_id'))
    )
    with op.batch_alter_table('fit_check', schema=None) as batch_op:
        batch_op.create_index('ix_fit_check_customer', ['customer_id'], unique=False)
        batch_op.create_index('ix_fit_check_sku', ['sku'], unique=False)

    op.create_table('post_purchase_case',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('reference', sa.String(length=32), nullable=False),
    sa.Column('order_line_id', sa.Uuid(), nullable=False),
    sa.Column('case_type', sa.String(length=16), nullable=False),
    sa.Column('reason', sa.String(length=16), nullable=False),
    sa.Column('status', sa.String(length=24), nullable=False),
    sa.Column('channel', sa.String(length=8), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("case_type = 'damage'", name=op.f('ck_post_purchase_case_type_damage')),
    sa.CheckConstraint("channel IN ('web', 'care')", name=op.f('ck_post_purchase_case_channel_enum')),
    sa.CheckConstraint("reason = 'damaged'", name=op.f('ck_post_purchase_case_reason_damaged')),
    sa.CheckConstraint("status IN ('submitted', 'evaluated', 'evaluation_failed')", name=op.f('ck_post_purchase_case_status_enum')),
    sa.ForeignKeyConstraint(['order_line_id'], ['order_line.id'], name=op.f('fk_post_purchase_case_order_line_id_order_line')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_post_purchase_case')),
    sa.UniqueConstraint('reference', name=op.f('uq_post_purchase_case_reference'))
    )
    with op.batch_alter_table('post_purchase_case', schema=None) as batch_op:
        batch_op.create_index('ix_case_line_status', ['order_line_id', 'status'], unique=False)

    op.create_table('case_evidence',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('object_reference', sa.String(length=255), nullable=False),
    sa.Column('media_type', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['case_id'], ['post_purchase_case.id'], name=op.f('fk_case_evidence_case_id_post_purchase_case')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_case_evidence'))
    )
    with op.batch_alter_table('case_evidence', schema=None) as batch_op:
        batch_op.create_index('ix_case_evidence_case', ['case_id'], unique=False)

    op.create_table('policy_decision',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('case_id', sa.Uuid(), nullable=False),
    sa.Column('rule_version_id', sa.Uuid(), nullable=False),
    sa.Column('input_hash', sa.String(length=128), nullable=False),
    sa.Column('outcome', sa.String(length=24), nullable=False),
    sa.Column('fee_minor', sa.Integer(), nullable=False),
    sa.Column('explanation', sa.Text(), nullable=False),
    sa.Column('channel', sa.String(length=8), nullable=False),
    sa.Column('decided_at', sa.DateTime(timezone=True), nullable=False),
    sa.CheckConstraint("channel IN ('web', 'care')", name=op.f('ck_policy_decision_channel_enum')),
    sa.CheckConstraint("outcome IN ('remedy_eligible', 'ineligible')", name=op.f('ck_policy_decision_outcome_enum')),
    sa.CheckConstraint('fee_minor >= 0', name=op.f('ck_policy_decision_fee_nonneg')),
    sa.ForeignKeyConstraint(['case_id'], ['post_purchase_case.id'], name=op.f('fk_policy_decision_case_id_post_purchase_case')),
    sa.ForeignKeyConstraint(['rule_version_id'], ['policy_rule_version.id'], name=op.f('fk_policy_decision_rule_version_id_policy_rule_version')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_policy_decision'))
    )
    with op.batch_alter_table('policy_decision', schema=None) as batch_op:
        batch_op.create_index('ix_policy_decision_case', ['case_id', 'decided_at'], unique=False)
        batch_op.create_index('ix_policy_decision_rule', ['rule_version_id'], unique=False)



def downgrade() -> None:
    with op.batch_alter_table('policy_decision', schema=None) as batch_op:
        batch_op.drop_index('ix_policy_decision_rule')
        batch_op.drop_index('ix_policy_decision_case')

    op.drop_table('policy_decision')
    with op.batch_alter_table('case_evidence', schema=None) as batch_op:
        batch_op.drop_index('ix_case_evidence_case')

    op.drop_table('case_evidence')
    with op.batch_alter_table('post_purchase_case', schema=None) as batch_op:
        batch_op.drop_index('ix_case_line_status')

    op.drop_table('post_purchase_case')
    with op.batch_alter_table('fit_check', schema=None) as batch_op:
        batch_op.drop_index('ix_fit_check_sku')
        batch_op.drop_index('ix_fit_check_customer')

    op.drop_table('fit_check')
    with op.batch_alter_table('asset', schema=None) as batch_op:
        batch_op.drop_index('ix_asset_customer')

    op.drop_table('asset')
    with op.batch_alter_table('payment_attempt', schema=None) as batch_op:
        batch_op.drop_index('ix_payment_attempt_order')

    op.drop_table('payment_attempt')
    with op.batch_alter_table('order_line', schema=None) as batch_op:
        batch_op.drop_index('ix_order_line_order')

    op.drop_table('order_line')
    with op.batch_alter_table('notification_delivery', schema=None) as batch_op:
        batch_op.drop_index('ix_notification_delivery_work_item')
        batch_op.drop_index('ix_notification_delivery_order_status')
        batch_op.drop_index('ix_notification_delivery_correlation')

    op.drop_table('notification_delivery')
    op.drop_table('job_sheet_version')
    with op.batch_alter_table('fulfilment_evidence', schema=None) as batch_op:
        batch_op.drop_index('ix_fulfilment_evidence_order')

    op.drop_table('fulfilment_evidence')
    with op.batch_alter_table('delivery_booking', schema=None) as batch_op:
        batch_op.drop_index('ix_delivery_booking_window')

    op.drop_table('delivery_booking')
    with op.batch_alter_table('capacity_hold', schema=None) as batch_op:
        batch_op.drop_index('ix_capacity_hold_window_status_expiry')
        batch_op.drop_index('ix_capacity_hold_customer')

    op.drop_table('capacity_hold')
    with op.batch_alter_table('session', schema=None) as batch_op:
        batch_op.drop_index('ix_session_user_expiry')

    op.drop_table('session')
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.drop_index('ix_orders_customer_status')

    op.drop_table('orders')
    with op.batch_alter_table('data_rights_request', schema=None) as batch_op:
        batch_op.drop_index('ix_data_rights_due')
        batch_op.drop_index('ix_data_rights_customer')

    op.drop_table('data_rights_request')
    with op.batch_alter_table('checkout_quote', schema=None) as batch_op:
        batch_op.drop_index('ix_checkout_quote_window')
        batch_op.drop_index('ix_checkout_quote_customer_expiry')

    op.drop_table('checkout_quote')
    with op.batch_alter_table('approved_policy_configuration', schema=None) as batch_op:
        batch_op.drop_index('ix_approved_policy_configuration_rule')
        batch_op.drop_index('ix_approved_policy_configuration_activation')

    op.drop_table('approved_policy_configuration')
    with op.batch_alter_table('work_item', schema=None) as batch_op:
        batch_op.drop_index('ix_work_item_status_created')

    op.drop_table('work_item')
    with op.batch_alter_table('processed_partner_event', schema=None) as batch_op:
        batch_op.drop_index('ix_processed_partner_event_aggregate')

    op.drop_table('processed_partner_event')
    with op.batch_alter_table('policy_rule_version', schema=None) as batch_op:
        batch_op.drop_index('ix_policy_rule_effective')

    op.drop_table('policy_rule_version')
    with op.batch_alter_table('outbox_event', schema=None) as batch_op:
        batch_op.drop_index('ix_outbox_status_occurred')
        batch_op.drop_index('ix_outbox_aggregate')

    op.drop_table('outbox_event')
    with op.batch_alter_table('idempotency_record', schema=None) as batch_op:
        batch_op.drop_index('ix_idempotency_record_expiry')

    op.drop_table('idempotency_record')
    with op.batch_alter_table('capacity_window', schema=None) as batch_op:
        batch_op.drop_index('ix_capacity_window_lookup')

    op.drop_table('capacity_window')
    with op.batch_alter_table('audit_log', schema=None) as batch_op:
        batch_op.drop_index('ix_audit_entity_occurred')
        batch_op.drop_index('ix_audit_actor')

    op.drop_table('audit_log')
    with op.batch_alter_table('app_user', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_app_user_role'))
        batch_op.drop_index(batch_op.f('ix_app_user_email'))

    op.drop_table('app_user')
