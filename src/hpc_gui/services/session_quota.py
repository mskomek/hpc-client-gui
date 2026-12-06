"""Resolve safe, consented quota queries from a connected profile.

Only one explicitly reviewed user-scope source is eligible for automatic
session queries. Provider adapters may parse more formats, but registration
alone does not grant permission to query them.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from hpc_gui.services.quota_monitor import (
    build_production_quota_backend_registry,
    quota_gate,
)

# These adapters have a reviewed identity-bound automatic query contract.
# Other registered adapters remain parse-only until their scope and subject
# semantics are independently verified for a connected session.
_SESSION_QUERY_BACKENDS = frozenset({"nersc-showquota-json"})


@dataclass(frozen=True)
class SessionQuotaRequest:
    state: str
    source: dict | None = None
    provider_id: str = ""
    subject: str = ""


def session_quota_backend_ids() -> frozenset[str]:
    """Return registry backends approved for automatic session queries."""
    registry = build_production_quota_backend_registry()
    return registry.ids & _SESSION_QUERY_BACKENDS


def session_quota_status(
    profile,
    *,
    connected: bool = False,
    authenticated_user: str | None = None,
) -> SessionQuotaRequest:
    """Validate quota policy without remote work; connected calls bind identity."""
    if not isinstance(profile, dict):
        return SessionQuotaRequest("not_configured")

    template = profile.get("provider_template")
    if not isinstance(template, dict):
        system = profile.get("system")
        template = system.get("provider_template") if isinstance(system, dict) else None
    if not isinstance(template, dict):
        return SessionQuotaRequest("not_configured")

    sources = template.get("quota_sources")
    if not isinstance(sources, list) or not sources:
        return SessionQuotaRequest("not_configured")
    # The UI has one quota status slot and no source selector. Choosing index 0
    # silently could show a different storage quota than the provider intended.
    if len(sources) != 1:
        return SessionQuotaRequest("incomplete/unsupported")
    source = sources[0]
    if not isinstance(source, dict):
        return SessionQuotaRequest("invalid_configuration")

    provider_id = template.get("profile_id")
    source_id = source.get("id")
    if not isinstance(provider_id, str) or not provider_id.strip():
        return SessionQuotaRequest("invalid_configuration")
    if not isinstance(source_id, str) or not source_id.strip():
        return SessionQuotaRequest("invalid_configuration")

    registry = build_production_quota_backend_registry()
    backend_ids = registry.ids & _SESSION_QUERY_BACKENDS
    # Validate configuration as if the connection and consent were present.
    # The actual consent and connection states are applied after all checks.
    state = quota_gate(
        source,
        backend_ids=backend_ids,
        connected=True,
        consented=True,
        subject_available=True,
    )
    if state != "eligible":
        return SessionQuotaRequest(state)

    if source.get("scope") != "user":
        return SessionQuotaRequest("incomplete/unsupported")
    backend = registry.get(str(source.get("backend_id") or ""))
    if backend is None:
        return SessionQuotaRequest("incomplete/unsupported")
    if source.get("command_template") != backend.build_command(source):
        return SessionQuotaRequest("invalid_configuration")

    profile_user = profile.get("username")
    profile_user = profile_user.strip() if isinstance(profile_user, str) else ""
    subject_template = source.get("subject_template", "")
    if subject_template not in ("", "{user}", profile_user):
        return SessionQuotaRequest("incomplete/unsupported")

    try:
        raw_timeout = source.get("timeout_seconds", 30)
        timeout = float(30 if raw_timeout is None else raw_timeout)
        if isinstance(raw_timeout, bool) or not isfinite(timeout) or timeout <= 0:
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        return SessionQuotaRequest("invalid_configuration")

    if source.get("consent") is not True:
        return SessionQuotaRequest("ready_not_enabled")
    if not connected:
        return SessionQuotaRequest("ready")

    authenticated_user = authenticated_user.strip() if isinstance(authenticated_user, str) else ""
    if not authenticated_user or not profile_user or profile_user != authenticated_user:
        return SessionQuotaRequest("incomplete/unsupported")
    return SessionQuotaRequest("eligible", dict(source), provider_id.strip(), authenticated_user)


def resolve_session_quota(profile, authenticated_user: str) -> SessionQuotaRequest:
    """Resolve a query only after binding the saved profile to SSH identity."""
    return session_quota_status(
        profile,
        connected=True,
        authenticated_user=authenticated_user,
    )
