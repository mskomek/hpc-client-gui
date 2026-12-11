"""Repeated plugin rescans must not repeat the same invalid-plugin warning."""
import logging
from types import SimpleNamespace

from hpc_gui.plugins import loader


def _problem(plugin_id, reason="bad manifest"):
    return SimpleNamespace(plugin_id=plugin_id, version="1.0", reason=reason)


def _warnings(caplog):
    return [r for r in caplog.records
            if r.name == loader.__name__ and r.levelno == logging.WARNING]


def test_same_problems_warn_once_and_changes_warn_again(caplog, monkeypatch):
    monkeypatch.setattr(loader, "_last_logged_problems", None)
    caplog.set_level(logging.DEBUG, logger=loader.__name__)

    loader._log_problems([_problem("a")])
    loader._log_problems([_problem("a")])
    assert len(_warnings(caplog)) == 1

    loader._log_problems([_problem("a"), _problem("b")])
    assert len(_warnings(caplog)) == 2

    loader._log_problems([])
    loader._log_problems([_problem("a")])
    assert len(_warnings(caplog)) == 3
    assert sum("Skipped" in r.getMessage() for r in caplog.records) == 4
