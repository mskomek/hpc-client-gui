"""R20 quota provider identity, consent, and source selection contracts."""
import pytest

from hpc_gui.services.session_quota import (
    resolve_session_quota,
    session_quota_backend_ids,
    session_quota_status,
)


def _source(**changes):
    return {
        "id": "scratch-source",
        "enabled": True,
        "consent": True,
        "backend_id": "nersc-showquota-json",
        "command_template": "showquota --json",
        "scope": "user",
        "subject_template": "{user}",
        **changes,
    }


def _profile(source=None, *, sources=None, nested=False, **profile_changes):
    template = {
        "profile_id": "provider-canonical-id",
        "quota_sources": list(sources) if sources is not None else [_source() if source is None else source],
    }
    profile = {"username": "fixture-user", **profile_changes}
    if nested:
        profile["system"] = {"provider_template": template}
    else:
        profile["provider_template"] = template
    return profile


@pytest.mark.unit
@pytest.mark.semantic
def test_provider_profile_id_and_quota_source_id_are_distinct_contract_fields():
    profile = _profile(nested=True)
    status = session_quota_status(profile)
    assert status.state == "ready"
    request = resolve_session_quota(profile, "fixture-user")
    assert request.state == "eligible"
    assert request.provider_id == "provider-canonical-id"
    assert request.source["id"] == "scratch-source"
    assert request.subject == "fixture-user"


@pytest.mark.unit
@pytest.mark.semantic
def test_only_session_reviewed_backend_is_advertised_for_automatic_queries():
    backend_ids = session_quota_backend_ids()
    assert backend_ids == frozenset({"nersc-showquota-json"})
    assert session_quota_status(_profile(_source(backend_id="lumi-quota"))).state == "incomplete/unsupported"


@pytest.mark.unit
@pytest.mark.semantic
def test_consent_and_connection_states_are_distinct_without_remote_work():
    profile = _profile(_source(consent=False))
    assert session_quota_status(profile).state == "ready_not_enabled"
    assert resolve_session_quota(profile, "fixture-user").state == "ready_not_enabled"

    consented = _profile()
    assert session_quota_status(consented).state == "ready"
    assert resolve_session_quota(consented, "fixture-user").state == "eligible"


@pytest.mark.unit
@pytest.mark.semantic
@pytest.mark.parametrize(
    "source,profile,expected",
    [
        (_source(scope="project"), {}, "incomplete/unsupported"),
        (_source(subject_template="other-user"), {}, "incomplete/unsupported"),
        (_source(command_template="unreviewed-command"), {}, "invalid_configuration"),
        (_source(timeout_seconds="invalid"), {}, "invalid_configuration"),
        (_source(timeout_seconds=0), {}, "invalid_configuration"),
        (_source(), {"username": "other-user"}, "incomplete/unsupported"),
    ],
)
def test_session_query_policy_rejects_scope_subject_command_timeout_and_identity(
    source, profile, expected
):
    assert resolve_session_quota(_profile(source, **profile), "fixture-user").state == expected


@pytest.mark.unit
@pytest.mark.semantic
def test_missing_ids_and_multiple_sources_fail_closed():
    missing_provider_id = _profile()
    missing_provider_id["provider_template"].pop("profile_id")
    assert session_quota_status(missing_provider_id).state == "invalid_configuration"

    missing_source_id = _profile(_source(id=""))
    assert session_quota_status(missing_source_id).state == "invalid_configuration"

    multiple = _profile(sources=[_source(), _source(id="home-source")])
    assert session_quota_status(multiple).state == "incomplete/unsupported"
    assert resolve_session_quota(multiple, "fixture-user").source is None


@pytest.mark.unit
@pytest.mark.semantic
def test_nested_provider_template_is_resolved_without_rewriting_it():
    profile = _profile(nested=True)
    before = profile["system"]["provider_template"].copy()
    request = resolve_session_quota(profile, "fixture-user")
    assert request.state == "eligible"
    assert profile["system"]["provider_template"] == before
