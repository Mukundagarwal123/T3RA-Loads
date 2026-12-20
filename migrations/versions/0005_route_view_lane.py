"""Expose ``lane`` on route_complete_shipments.

``shipments.lane`` already exists (0001) and both phases now write it with
T3RA-Loads' rule, so only the view changes: ``lane`` is appended as its last
column, as in the T3RA-Loads table.

Revision ID: 0005
"""
from __future__ import annotations

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

_SELECT = """
    SELECT s.id, s.shipment_num, s.shipment_id, s.equipment,
           s.origin_city, s.origin_state, s.origin_zip,
           s.destination_city, s.destination_state, s.destination_zip,
           s.total_stops, s.pickup_date, s.delivery_date, s.customer_name, c.name AS carrier_name,
           s.customer_freight_cost, s.carrier_freight_cost, s.customer_total_cost, s.carrier_total_cost,
           s.created_at, s.updated_at, s.origin_kma, s.destination_kma, s.kma_mapped_at,
           c.carrier_id AS carrier_id, s.carrier_id_source, s.carrier_am{extra}
    FROM shipments s
    LEFT JOIN carriers c ON c.uuid = s.carrier_id
    WHERE s.finalized_at IS NOT NULL
"""


def _view(extra: str) -> str:
    return "VIEW route_complete_shipments WITH (security_invoker = true) AS" + _SELECT.format(extra=extra)


def upgrade() -> None:
    # Appending a column can be done in place, which keeps existing GRANTs.
    op.execute("CREATE OR REPLACE " + _view(", s.lane"))


def downgrade() -> None:
    # A column cannot be removed in place; GRANTs on the view have to be re-issued.
    op.execute("DROP VIEW IF EXISTS route_complete_shipments;")
    op.execute("CREATE " + _view(""))
