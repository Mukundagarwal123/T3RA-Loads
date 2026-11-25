"""Archive table for draft / canceled shipments.

A shipment that reaches a draft or canceled status is moved out of ``shipments``
into ``archived_shipments`` in one statement, so it disappears from the dashboard
and the Spot Bid views but is kept for audit.

The table has the same columns as ``shipments`` (copied with LIKE, so the types
match) plus ``archived_at`` / ``archive_reason``. It is append-only history: no
unique key on ``shipment_num``, because a load can be revived in Turvo and then
canceled again. Rows already stored with one of these statuses are moved here
by this migration.

Revision ID: 0002
"""
from __future__ import annotations

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

_REMOVAL_STATUSES = "('draft', 'canceled', 'cancelled')"


def upgrade() -> None:
    # No DEFAULTS: `id` must not draw from shipments' sequence, and every value
    # is copied from the source row anyway.
    op.execute(
        """
        CREATE TABLE archived_shipments (
            LIKE shipments,
            archived_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            archive_reason TEXT,
            archive_id     BIGSERIAL PRIMARY KEY
        );
        """
    )
    op.execute("CREATE INDEX idx_archived_shipments_shipment_num ON archived_shipments (shipment_num);")
    op.execute("CREATE INDEX idx_archived_shipments_shipment_id ON archived_shipments (shipment_id);")
    op.execute("CREATE INDEX idx_archived_shipments_archived_at ON archived_shipments (archived_at DESC);")

    # One-time clean-up of rows that were stored before removal existed.
    op.execute(
        f"""
        WITH moved AS (
            DELETE FROM shipments
            WHERE lower(btrim(status)) IN {_REMOVAL_STATUSES}
            RETURNING *
        )
        INSERT INTO archived_shipments
        SELECT moved.*, NOW(), lower(btrim(moved.status))
        FROM moved;
        """
    )


def downgrade() -> None:
    # Put the archived rows back so a downgrade does not lose data.
    op.execute(
        """
        INSERT INTO shipments
        SELECT a.id, a.shipment_num, a.shipment_id, a.pickup_date, a.delivery_date, a.customer_name,
               a.carrier_name, a.carrier_id, a.carrier_id_source, a.carrier_am,
               a.customer_freight_cost, a.carrier_freight_cost, a.customer_total_cost, a.carrier_total_cost,
               a.equipment, a.origin_city, a.origin_state, a.origin_zip,
               a.destination_city, a.destination_state, a.destination_zip, a.total_stops,
               a.origin_kma, a.destination_kma, a.kma_mapped_at,
               a.is_covered, a.covered_equipment, a.equipment_raw, a.lane, a.lane_raw, a.transport_mode,
               a.status, a.gs_rate, a.dat_rate, a.gs_confidence_score,
               a.lh_margin, a.gs_margin, a.dat_margin, a.t_margin, a.covered_date,
               a.carrier_notes, a.notes, a.notes_updated_at, a.carrier_notes_updated_at,
               a.finalized_at, a.created_at, a.updated_at
        FROM archived_shipments a
        WHERE NOT EXISTS (SELECT 1 FROM shipments s WHERE s.shipment_num = a.shipment_num);
        """
    )
    op.execute("DROP TABLE IF EXISTS archived_shipments;")
