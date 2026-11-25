"""Keeps ``shipments.carrier_id`` -> ``carriers.uuid`` satisfiable.

``shipments.carrier_id`` (and ``archived_shipments.carrier_id``) hold the
carrier's ``carriers.uuid`` and are foreign keys to it. Callers still work with
the *Turvo* carrier id (``carriers.carrier_id``): :func:`carrier_uuid_expr`
turns it into the uuid inside the SQL statement.

Shipments arrive from several paths (covered webhook, completion, refresh job,
backfills), and none of them can know whether the carrier's details have been
synced yet. So every statement that writes a carrier first calls
:func:`ensure_carrier_stubs` on the *same cursor*: an id-only row is inserted if
the carrier is new, in the same transaction as the shipment. ``sync_carrier``
fills the details in afterwards; a stub is recognisable by its NULL ``name``.
"""
from __future__ import annotations

from typing import Iterable

from t3ra_unified.config import get_settings


def carrier_uuid_expr(turvo_id_sql: str = "%(carrier_id)s") -> str:
    """SQL scalar subquery: the ``carriers.uuid`` for a Turvo carrier id (NULL if none).

    ``turvo_id_sql`` is a bind placeholder (``%(carrier_id)s``) or a column
    (``v.carrier_id``) holding the Turvo id.
    """
    return f"(SELECT uuid FROM {get_settings().carrier_table} WHERE carrier_id = {turvo_id_sql})"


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
