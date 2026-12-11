"""Compose the Jobs cluster status controller from workspace bindings."""

from __future__ import annotations

from typing import Any, Callable

from hpc_gui.jobs.provider_status_controller import (
    ProviderStatusBindings,
    ProviderStatusController,
)


def build_provider_status_controller(
    *, state: dict[str, Any], state_lock: Any, kwargs: dict[str, Any],
    refresh_status: Callable | None, has_status_capability: Callable | None,
    generation: Callable | None, post: Callable, cluster: Any, host: Any,
    show_raw_viewer: Callable,
) -> ProviderStatusController:
    """Build the cluster-status controller for the current Jobs workspace."""
    return ProviderStatusController(ProviderStatusBindings(
        state=state, state_lock=state_lock, kwargs=kwargs,
        refresh_status=refresh_status, has_status_capability=has_status_capability,
        generation=generation, post=post, table=cluster.servers_table,
        servers_text=cluster.servers_text, servers_box=cluster.servers_box,
        status_text=cluster.status_text, last_update_text=cluster.last_update,
        refresh_button=cluster.refresh, raw_button=cluster.raw_status,
        page_sizer=cluster.sizer, host=host, show_raw_viewer=show_raw_viewer,
    ))
