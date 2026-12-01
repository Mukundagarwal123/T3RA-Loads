"""Every Covered write to an existing row must move ``updated_at``.

The column has a default but no trigger, so a statement that does not name it
leaves the row looking untouched since it was inserted.
"""

from __future__ import annotations

import inspect

import pytest

from t3ra_unified.covered import repository as repo


@pytest.mark.parametrize(
    "writer",
    [repo.upsert_final_record, repo.overwrite_preserving_rates, repo.batch_update_preserving_rates],
)
def test_covered_write_paths_stamp_updated_at(writer):
    source = inspect.getsource(writer)
    # Strip the longer column names that merely end in "updated_at".
    source = source.replace("notes_updated_at", "")
    assert "updated_at = NOW()" in source
