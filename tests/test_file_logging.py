"""Log files: appended across runs, with details and crash tracebacks."""

from __future__ import annotations

import logging

from t3ra_unified.config import get_settings
from t3ra_unified.observability import AppendingFileHandler, _build_file_handler


def _settings(tmp_path):
    return get_settings().model_copy(update={"log_dir": str(tmp_path)})


def _write(settings, message, **extra):
    handler = _build_file_handler(settings, "svc")
    record = logging.makeLogRecord({"msg": message, "service_name": "svc", **extra})
    handler.handle(record)
    handler.close()


def test_a_second_run_appends(tmp_path):
    _write(_settings(tmp_path), "first run")
    _write(_settings(tmp_path), "second run")
    text = (tmp_path / "svc.log").read_text(encoding="utf-8")
    assert text.index("first run") < text.index("second run")


def test_extra_details_are_written(tmp_path):
    _write(_settings(tmp_path), "Upstream failed", status_code=502)
    assert "Upstream failed | status_code=502" in (tmp_path / "svc.log").read_text(encoding="utf-8")


def test_an_empty_log_dir_disables_the_file():
    assert _build_file_handler(get_settings().model_copy(update={"log_dir": ""}), "svc") is None


def test_a_blocked_rotation_keeps_appending(tmp_path, monkeypatch):
    path = tmp_path / "svc.log"
    (tmp_path / "svc.log.1").write_text("old backup", encoding="utf-8")
    handler = AppendingFileHandler(path, maxBytes=1, backupCount=2, encoding="utf-8")

    def locked(*args):
        raise PermissionError("in use")

    monkeypatch.setattr("os.replace", locked)
    handler.handle(logging.makeLogRecord({"msg": "one"}))
    handler.handle(logging.makeLogRecord({"msg": "two"}))
    handler.close()

    assert path.read_text(encoding="utf-8").split() == ["one", "two"]
    assert (tmp_path / "svc.log.1").read_text(encoding="utf-8") == "old backup"
