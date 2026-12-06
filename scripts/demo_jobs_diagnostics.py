"""Failure details for the demo's submitted-job refresh acceptance."""


def job_refresh_failure_message(
    error, *, jobs, session_state, slurm, table, refresh_seq_before,
    refresh_in_flight_before, refresh_closed_before, refresh_job_ids,
):
    jobs_state = jobs._wx_jobs_state
    raw_items = jobs_state.get("raw_items", [])
    raw_job_ids = [
        str(item.get("job_id", item.get("id", "")))
        if isinstance(item, dict) else str(getattr(item, "job_id", ""))
        for item in raw_items
    ]
    visible_job_ids = [
        table.GetItemText(index, 0) for index in range(table.GetItemCount())
    ]

    observed_refresh_job_ids = list(refresh_job_ids)
    refresh_owner = getattr(jobs._wx_jobs_refresh_jobs, "__self__", None)
    refresh_bindings = getattr(refresh_owner, "bindings", None)
    list_jobs = getattr(refresh_bindings, "list_jobs", None)
    try:
        direct_result = list_jobs() if callable(list_jobs) else None
        direct_rows = (
            direct_result.get("jobs", ())
            if isinstance(direct_result, dict) else direct_result or ()
        )
        direct_job_ids = [
            str(item.get("job_id", item.get("id", "")))
            if isinstance(item, dict) else str(getattr(item, "job_id", ""))
            for item in direct_rows
        ]
    except Exception as diagnostic_error:
        direct_job_ids = [
            f"callback-error:{type(diagnostic_error).__name__}:{diagnostic_error}"
        ]

    session_slurm = (session_state.get("session") or {}).get("slurm")
    try:
        top_level = jobs.GetTopLevelParent()
        top_level_iconized = bool(top_level and top_level.IsIconized())
    except (AttributeError, RuntimeError):
        top_level_iconized = "unavailable"
    return (
        f"{error}; submitted={slurm.submitted}; squeue={slurm.squeue('user')!r}; "
        f"refresh_status={jobs_state.get('jobs_refresh_status')!r}; "
        f"refresh_error={jobs_state.get('jobs_refresh_error')!r}; "
        f"refresh_seq={jobs_state.get('jobs_refresh_seq')!r}; "
        f"applied_seq={jobs_state.get('jobs_refresh_applied_seq')!r}; "
        f"refresh_seq_before={refresh_seq_before!r}; "
        f"refresh_in_flight_before={refresh_in_flight_before!r}; "
        f"refresh_closed_before={refresh_closed_before!r}; "
        f"refresh_closed={jobs_state.get('closed')!r}; "
        f"refresh_minimized={jobs_state.get('minimized')!r}; "
        f"top_level_iconized={top_level_iconized!r}; "
        f"refresh_in_flight={jobs_state.get('in_flight')!r}; "
        f"refresh_pending={jobs_state.get('refresh_pending')!r}; "
        f"refresh_callback_job_ids={observed_refresh_job_ids!r}; "
        f"session_slurm_is_demo={session_slurm is slurm}; "
        f"direct_job_ids={direct_job_ids!r}; "
        f"raw_job_ids={raw_job_ids!r}; visible_job_ids={visible_job_ids!r}"
    )
