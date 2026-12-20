"""The shipments -> carriers foreign key: stubs keep it satisfiable."""
from t3ra_unified.db.carriers import ensure_carrier_stubs


class FakeCursor:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params=None):
        self.calls.append((sql, params))


def test_stubs_are_inserted_sorted_and_deduplicated():
    cur = FakeCursor()
    ensure_carrier_stubs(cur, [30, None, 10, 30, "20"])

    (sql, params), = cur.calls
    assert "ON CONFLICT (carrier_id) DO NOTHING" in sql
    assert params == ([10, 20, 30],)


def test_no_ids_means_no_statement():
    cur = FakeCursor()
    ensure_carrier_stubs(cur, [None, None])
    ensure_carrier_stubs(cur, [])
    assert cur.calls == []
