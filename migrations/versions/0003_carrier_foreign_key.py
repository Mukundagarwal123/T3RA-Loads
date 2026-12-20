"""shipments.carrier_id -> carriers.carrier_id foreign key.

* Every ``carrier_id`` already on a shipment but missing from ``carriers`` gets an
  id-only stub row (``name`` NULL) so the constraint can hold; ``sync_carrier``
  fills the details in the next time that carrier is seen.
* The FK is added ``NOT VALID`` then validated, so the table is not locked for
  the whole scan. ``ON DELETE RESTRICT``: deleting a carrier that has loads fails
  instead of silently orphaning or deleting them. The column stays nullable
  (loads whose carrier could not be resolved).
* ``archived_shipments`` deliberately has no FK: archiving must never fail
  because of a carrier problem.

Revision ID: 0003
"""
from __future__ import annotations

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO carriers (carrier_id)
        SELECT DISTINCT carrier_id FROM shipments WHERE carrier_id IS NOT NULL
        ON CONFLICT (carrier_id) DO NOTHING;
        """
    )
    op.execute(
        """
        ALTER TABLE shipments
            ADD CONSTRAINT fk_shipments_carrier
            FOREIGN KEY (carrier_id) REFERENCES carriers (carrier_id)
            ON DELETE RESTRICT NOT VALID;
        """
    )
    op.execute("ALTER TABLE shipments VALIDATE CONSTRAINT fk_shipments_carrier;")


def downgrade() -> None:
    op.execute("ALTER TABLE shipments DROP CONSTRAINT IF EXISTS fk_shipments_carrier;")
