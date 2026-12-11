# Preserved Qt compatibility code

`legacy_qt/hpc_gui/ui` preserves the former PySide6 UI for reference and
optional compatibility work. The production application, default tests, and
release packages use wxPython and do not import or install Qt.

The mapped Qt regressions are in `tests_legacy_qt/`. Install the normal test
environment and then the Qt-only lock before selecting the isolated pytest
configuration:

```powershell
python -m pip install -r requirements-dev.txt
python -m pip install -r legacy_qt/requirements-test.lock
python -m pytest -c tests_legacy_qt/pytest.ini tests_legacy_qt
```

```bash
python -m pip install -r requirements-dev.txt
python -m pip install -r legacy_qt/requirements-test.lock
python -m pytest -c tests_legacy_qt/pytest.ini tests_legacy_qt
```

The legacy-only GUI probes are also preserved under `legacy_qt/scripts/`.
They require the optional Qt environment and are not part of release smoke.
These optional tests are excluded from the default release suite and package
dependency graph. Do not add imports from this tree to `src/hpc_gui`.
