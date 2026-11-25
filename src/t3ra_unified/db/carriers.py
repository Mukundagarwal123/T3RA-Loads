"""Keeps ``shipments.carrier_id`` -> ``carriers.carrier_id`` satisfiable.

``shipments.carrier_id`` is a foreign key. Shipments arrive from several paths
(covered webhook, completion, refresh job, backfills), and none of them can
know whether the carrier's details have been synced yet. So every statement that
writes a ``carrier_id`` first calls :func:`ensure_carrier_stubs` on the *same
cursor*: an id-only row is inserted if the carrier is new, in the same
transaction as the shipment. ``sync_carrier`` fills the details in afterwards;
a stub is recognisable by its NULL ``name``.
"""
from __future__ import annotations

from typing import Iterable

from t3ra_unified.config import get_settings


def ensure_carrier_stubs(cur, carrier_ids: Iterable[int | None]) -> None:
    """Insert an id-only carrier row for each id not already on file."""
    # Sorted so concurrent writers take row locks in one order and cannot deadlock.
    ids = sorted({int(c) for c in carrier_ids if c is not None})
    if not ids:
        return
    cur.execute(
        f"INSERT INTO {get_settings().carrier_table} (carrier_id) "
        "SELECT unnest(%s::bigint[]) ON CONFLICT (carrier_id) DO NOTHING",
        (ids,),
    )
