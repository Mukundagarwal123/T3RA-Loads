"""carriers.uuid primary key; shipments / archived_shipments reference it.

* ``carriers`` gets ``uuid`` (random UUID) as its primary key. The Turvo id stays
  on ``carriers.carrier_id`` (unique, NOT NULL) and is how Turvo data is matched.
  The old ``carriers.id`` column is kept as a plain column, no longer the key.
* ``shipments.carrier_id`` and ``archived_shipments.carrier_id`` stop holding the
  Turvo id: they now hold ``carriers.uuid`` and are foreign keys to it
  (``ON DELETE RESTRICT``). ``carrier_name`` is dropped from both tables; the
  name lives only in ``carriers.name``.
* Rows whose Turvo carrier id was never resolved lose their stored carrier name
  (there is no carrier row to point at). Loads with a Turvo id lose nothing.
* The two Spot Bid views are recreated with the same names, columns and order:
  ``carrier_name`` / ``carrier`` now come from ``carriers.name`` and the view's
  ``carrier_id`` is still the Turvo id.

Revision ID: 0004
"""
from __future__ import annotations

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def _drop_views() -> None:
    op.execute("DROP VIEW IF EXISTS covered_loads.covered_loads;")
    op.execute("DROP VIEW IF EXISTS route_complete_shipments;")


def _create_views(*, carrier_name: str, carrier_turvo_id: str, join: str) -> None:
    op.execute(
        f"""
        CREATE VIEW route_complete_shipments WITH (security_invoker = true) AS
        SELECT s.id, s.shipment_num, s.shipment_id, s.equipment,
               s.origin_city, s.origin_state, s.origin_zip,
               s.destination_city, s.destination_state, s.destination_zip,
               s.total_stops, s.pickup_date, s.delivery_date, s.customer_name, {carrier_name} AS carrier_name,
               s.customer_freight_cost, s.carrier_freight_cost, s.customer_total_cost, s.carrier_total_cost,
               s.created_at, s.updated_at, s.origin_kma, s.destination_kma, s.kma_mapped_at,
               {carrier_turvo_id} AS carrier_id, s.carrier_id_source, s.carrier_am
        FROM shipments s
        {join}
        WHERE s.finalized_at IS NOT NULL;
        """
    )
    op.execute(
        f"""
        CREATE VIEW covered_loads.covered_loads WITH (security_invoker = true) AS
        SELECT s.shipment_num, s.shipment_id, s.lane, s.lane_raw, s.pickup_date, s.delivery_date,
               s.covered_equipment AS equipment, s.transport_mode,
               s.customer_name AS customer, {carrier_name} AS carrier, s.carrier_am, s.status,
               s.customer_freight_cost, s.customer_total_cost, s.carrier_freight_cost, s.carrier_total_cost,
               s.gs_rate, s.dat_rate, s.lh_margin, s.gs_margin, s.dat_margin, s.t_margin, s.covered_date,
               s.gs_confidence_score, s.equipment_raw, s.finalized_at,
               s.carrier_notes, s.notes, s.notes_updated_at, s.carrier_notes_updated_at
        FROM shipments s
        {join}
        WHERE s.is_covered;
        """
    )


def upgrade() -> None:
    op.execute("ALTER TABLE carriers ADD COLUMN uuid UUID NOT NULL DEFAULT gen_random_uuid();")

    # Every carrier id on an archived row needs a carriers row to point at
    # (shipments' ids were already stubbed by 0003).
    op.execute(
        """
        INSERT INTO carriers (carrier_id)
        SELECT DISTINCT carrier_id FROM archived_shipments WHERE carrier_id IS NOT NULL
        ON CONFLICT (carrier_id) DO NOTHING;
        """
    )

    for table in ("shipments", "archived_shipments"):
        op.execute(f"ALTER TABLE {table} ADD COLUMN carrier_uuid UUID;")
        op.execute(
            f"UPDATE {table} t SET carrier_uuid = c.uuid FROM carriers c WHERE c.carrier_id = t.carrier_id;"
        )

    _drop_views()
    op.execute("ALTER TABLE shipments DROP CONSTRAINT IF EXISTS fk_shipments_carrier;")
    for table in ("shipments", "archived_shipments"):
        op.execute(f"ALTER TABLE {table} DROP COLUMN carrier_name, DROP COLUMN carrier_id;")
        op.execute(f"ALTER TABLE {table} RENAME COLUMN carrier_uuid TO carrier_id;")

    op.execute("ALTER TABLE carriers DROP CONSTRAINT carriers_pkey;")
    op.execute("ALTER TABLE carriers ADD PRIMARY KEY (uuid);")

    op.execute(
        """
        ALTER TABLE shipments
            ADD CONSTRAINT fk_shipments_carrier
            FOREIGN KEY (carrier_id) REFERENCES carriers (uuid) ON DELETE RESTRICT;
        """
    )
    op.execute(
        """
        ALTER TABLE archived_shipments
            ADD CONSTRAINT fk_archived_shipments_carrier
            FOREIGN KEY (carrier_id) REFERENCES carriers (uuid) ON DELETE RESTRICT;
        """
    )
    op.execute("CREATE INDEX idx_rcs_carrier_id ON shipments (carrier_id);")
    op.execute("CREATE INDEX idx_archived_shipments_carrier_id ON archived_shipments (carrier_id);")

    _create_views(
        carrier_name="c.name",
        carrier_turvo_id="c.carrier_id",
        join="LEFT JOIN carriers c ON c.uuid = s.carrier_id",
    )


def downgrade() -> None:
    _drop_views()
    op.execute("ALTER TABLE shipments DROP CONSTRAINT IF EXISTS fk_shipments_carrier;")
    op.execute("ALTER TABLE archived_shipments DROP CONSTRAINT IF EXISTS fk_archived_shipments_carrier;")

    # Names come back from carriers.name (the name the load carried at the time is gone).
    for table in ("shipments", "archived_shipments"):
        op.execute(f"ALTER TABLE {table} ADD COLUMN carrier_name TEXT, ADD COLUMN carrier_turvo_id BIGINT;")
        op.execute(
            f"""
            UPDATE {table} t SET carrier_name = c.name, carrier_turvo_id = c.carrier_id
            FROM carriers c WHERE c.uuid = t.carrier_id;
            """
        )
        op.execute(f"ALTER TABLE {table} DROP COLUMN carrier_id;")
        op.execute(f"ALTER TABLE {table} RENAME COLUMN carrier_turvo_id TO carrier_id;")

    op.execute("DROP INDEX IF EXISTS idx_archived_shipments_carrier_id;")
    op.execute("CREATE INDEX idx_rcs_carrier_id ON shipments (carrier_id);")

    op.execute("ALTER TABLE carriers DROP CONSTRAINT carriers_pkey;")
    op.execute("ALTER TABLE carriers ADD PRIMARY KEY (id);")
    op.execute("ALTER TABLE carriers DROP COLUMN uuid;")

    op.execute(
        """
        ALTER TABLE shipments
            ADD CONSTRAINT fk_shipments_carrier
            FOREIGN KEY (carrier_id) REFERENCES carriers (carrier_id) ON DELETE RESTRICT;
        """
    )
    _create_views(carrier_name="s.carrier_name", carrier_turvo_id="s.carrier_id", join="")
