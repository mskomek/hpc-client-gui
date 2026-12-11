import pytest

from hpc_gui.services.quota_monitor import quota_gate, quota_state_for_profile


@pytest.mark.unit
@pytest.mark.semantic
def test_quota_gate_never_works_without_command_or_when_disabled():
    assert quota_gate(None) == "not_configured"
    assert quota_gate({"command_template": ""}) == "not_configured"
    assert quota_gate({"enabled": False, "command_template": "quota", "backend_id": "x"}) == "disabled"


@pytest.mark.unit
@pytest.mark.semantic
def test_quota_gate_requires_reviewed_backend_and_subject():
    source = {"enabled": True, "command_template": "quota {user}", "backend_id": "x"}
    assert quota_gate(source) == "incomplete/unsupported"
    assert quota_gate(source, backend_ids={"x"}, subject_available=False) == "incomplete/unsupported"


@pytest.mark.unit
@pytest.mark.semantic
def test_quota_gate_requires_consent_and_connection():
    source = {"enabled": True, "consent": True, "command_template": "quota {user}", "backend_id": "x"}
    assert quota_gate(source, backend_ids={"x"}) == "ready"
    assert quota_gate({**source, "consent": False}, backend_ids={"x"}) == "ready_not_enabled"
    assert quota_gate(source, backend_ids={"x"}, connected=True) == "eligible"


@pytest.mark.unit
@pytest.mark.semantic
def test_quota_gate_rejects_multiline_commands():
    source = {"enabled": True, "command_template": "quota\nrm", "backend_id": "x"}
    assert quota_gate(source, backend_ids={"x"}) == "invalid_configuration"


@pytest.mark.unit
@pytest.mark.semantic
def test_quota_state_reads_profile_provider_template():
    profile = {"provider_template": {"quota_sources": [{
        "enabled": True, "consent": True, "backend_id": "x", "command_template": "quota {user}"
    }]}}
    assert quota_state_for_profile(profile, backend_ids={"x"}, connected=True) == "eligible"
    assert quota_state_for_profile({}) == "not_configured"


@pytest.mark.unit
@pytest.mark.semantic
def test_quota_gate_rejects_unknown_scope():
    source = {"enabled": True, "command_template": "quota", "backend_id": "x", "scope": "all"}
    assert quota_gate(source, backend_ids={"x"}) == "invalid_configuration"


@pytest.mark.unit
@pytest.mark.semantic
@pytest.mark.parametrize("timeout", [0, -1, True, "invalid", float("inf"), float("nan")])
def test_quota_gate_rejects_invalid_timeout(timeout):
    source = {
        "enabled": True,
        "consent": True,
        "command_template": "quota",
        "backend_id": "x",
        "timeout_seconds": timeout,
    }
    assert quota_gate(source, backend_ids={"x"}, connected=True) == "invalid_configuration"


@pytest.mark.unit
@pytest.mark.semantic
def test_quota_profile_state_rejects_ambiguous_multiple_sources():
    profile = {"provider_template": {"quota_sources": [
        {"enabled": True, "consent": True, "backend_id": "x", "command_template": "quota"},
        {"enabled": True, "consent": True, "backend_id": "x", "command_template": "quota"},
    ]}}
    assert quota_state_for_profile(profile, backend_ids={"x"}, connected=True) == "incomplete/unsupported"
