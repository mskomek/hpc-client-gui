"""Pure formatting and interpretation for the selected Slurm job Details page."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from hpc_gui.core.i18n import t

UNKNOWN = {"", "(null)", "null", "n/a", "na", "unknown", "none", "undefined"}


@dataclass(frozen=True)
class DetailRow:
    key: str
    label_key: str
    value: str
    action: str = ""
    hidden: bool = False


@dataclass(frozen=True)
class DetailSection:
    key: str
    title_key: str
    rows: tuple[DetailRow, ...]


@dataclass(frozen=True)
class DetailsHeader:
    job_id: str
    name: str
    state: str
    updated: str
    state_kind: str


@dataclass(frozen=True)
class DetailsProgress:
    percent: int
    runtime: str
    limit: str
    ends: str
    left: str


@dataclass(frozen=True)
class JobDetailsViewModel:
    header: DetailsHeader
    progress: DetailsProgress | None
    pending_reason: str
    sections: tuple[DetailSection, ...]
    all_fields: tuple[tuple[str, str], ...]
    accounting_summary: str
    warning: str


def parse_duration(value: str) -> int | None:
    text = str(value or "").strip()
    if text.lower() in UNKNOWN or text.upper() in {"UNLIMITED", "INFINITE"}:
        return None
    match = re.fullmatch(r"(?:(\d+)-)?(\d+):(\d{1,2})(?::(\d{1,2}))?", text)
    if not match:
        return None
    days, first, second, third = match.groups()
    if third is None:
        hours, minutes, seconds = 0, int(first), int(second)
    else:
        hours, minutes, seconds = int(first), int(second), int(third)
    return ((int(days or 0) * 24 + hours) * 60 + minutes) * 60 + seconds


def format_duration(seconds: int | None) -> str:
    if seconds is None or seconds < 0:
        return "—"
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{days}-{hours:02}:{minutes:02}:{seconds:02}" if days else f"{hours:02}:{minutes:02}:{seconds:02}"


def parse_tres(value: str) -> dict[str, str]:
    pairs = {}
    for part in str(value or "").split(","):
        key, sep, item = part.strip().partition("=")
        if sep:
            pairs[key.strip()] = item.strip()
    return pairs


def _gpu_value(fields: dict[str, str], alloc_tres: str) -> str:
    sources = " ".join(fields.get(key, "") for key in ("TresPerNode", "TresPerJob")) + " " + alloc_tres
    matches = re.findall(r"gres(?::|/)gpu(?::(?:[^:=,\s]+:)?(\d+)|=(\d+))", sources, re.I)
    if not matches:
        return ""
    counts = [next((part for part in pair if part), "1") for pair in matches]
    return f"GPU × {sum(int(count) for count in counts)}"


def memory_gib(value: str) -> str:
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([KMGTP]?)\s*(?:B)?\s*", str(value or ""), re.I)
    if not match:
        return "—"
    amount, unit = float(match.group(1)), match.group(2).upper()
    factors = {"": 1 / 1024**3, "K": 1 / 1024**2, "M": 1 / 1024, "G": 1, "T": 1024, "P": 1024**2}
    return f"{amount * factors[unit]:.1f} GiB"


def _known(value: Any) -> str:
    text = str(value or "").strip()
    return "" if text.lower() in UNKNOWN else text


def _timestamp(value: str, now: datetime) -> datetime | None:
    text = _known(value)
    if not text:
        return None
    for pattern in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(text.rstrip("Z"), pattern)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).replace(tzinfo=None)
    except ValueError:
        return None


def _date(value: str, now: datetime, language: str = "en") -> str:
    parsed = _timestamp(value, now)
    if not parsed:
        return "—"
    return _format_date(parsed, language)


def _format_date(parsed: datetime, language: str) -> str:
    months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    if str(language).lower().startswith("tr"):
        months = ("Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara")
    return f"{parsed.day} {months[parsed.month - 1]} {parsed:%H:%M}"


def _fields_value(fields: dict[str, str], *keys: str) -> str:
    for key in keys:
        value = _known(fields.get(key))
        if value:
            return value
    return ""


_PENDING = {
    "priority": "jobs.details_reason_priority", "resources": "jobs.details_reason_resources",
    "dependency": "jobs.details_reason_dependency", "qosmaxjobsperuserlimit": "jobs.details_reason_qos_limit",
    "assocgrpcpulimit": "jobs.details_reason_cpu_limit", "reqnodenotavail": "jobs.details_reason_nodes",
    "begintime": "jobs.details_reason_begin_time", "jobhelduser": "jobs.details_reason_held_user",
    "jobheldadmin": "jobs.details_reason_held_admin",
}


def build_details_view_model(fields: dict[str, str], row: dict, context, accounting_rows, now: datetime) -> JobDetailsViewModel:
    """Build immutable UI data while retaining unknown scontrol fields in order."""
    fields = dict(fields or {})
    row = row if isinstance(row, dict) else {}
    state = _fields_value(fields, "JobState") or str(row.get("state") or getattr(context, "state", ""))
    state_upper = state.upper().split()[0] if state else ""
    kind = "green" if state_upper in {"RUNNING", "COMPLETING"} else "amber" if state_upper in {"PENDING", "CONFIGURING"} else "red" if state_upper in {"FAILED", "TIMEOUT", "OUT_OF_MEMORY", "NODE_FAIL", "CANCELLED"} else "blue" if state_upper == "COMPLETED" else "neutral"
    job_id = _fields_value(fields, "JobId") or str(row.get("job_id") or getattr(context, "job_id", ""))
    name = _fields_value(fields, "JobName") or str(row.get("name") or getattr(context, "name", ""))
    progress = None
    runtime = _fields_value(fields, "RunTime", "Elapsed") or str(getattr(context, "elapsed", ""))
    limit = _fields_value(fields, "TimeLimit") or str(getattr(context, "time_limit", ""))
    runtime_seconds, limit_seconds = parse_duration(runtime), parse_duration(limit)
    estimated_end = None
    running = state.upper().split()[0] in {"RUNNING", "COMPLETING"} if state else False
    if running and runtime_seconds is not None and limit_seconds and limit_seconds > 0:
        pct = min(100, round(100 * runtime_seconds / limit_seconds))
        # Prefer the scheduler's own projected EndTime over the local clock.
        end = _timestamp(_fields_value(fields, "EndTime"), now) or (
            now + timedelta(seconds=max(0, limit_seconds - runtime_seconds))
        )
        estimated_end = end
        progress = DetailsProgress(pct, format_duration(runtime_seconds), format_duration(limit_seconds), end.strftime("%H:%M"), format_duration(max(0, limit_seconds - runtime_seconds)))
    reason = _fields_value(fields, "Reason") or str(row.get("reason") or getattr(context, "reason", ""))
    pending_reason = ""
    if state_upper in {"PENDING", "CONFIGURING"} and reason:
        key = _PENDING.get(reason.casefold())
        pending_reason = (key or reason)

    language = getattr(context, "language", "en")
    submit, eligible, started, ended = (_fields_value(fields, key) for key in ("SubmitTime", "EligibleTime", "StartTime", "EndTime"))
    submit_dt, start_dt = _timestamp(submit, now), _timestamp(started, now)
    queue_wait = format_duration(int((start_dt - submit_dt).total_seconds())) if submit_dt and start_dt else "—"
    nodes = _fields_value(fields, "NumNodes") or str(row.get("nodes") or getattr(context, "nodes", ""))
    nodelist = _fields_value(fields, "NodeList", "SchedNodeList") or str(getattr(context, "nodelist", ""))
    cpu_count = _fields_value(fields, "NumCPUs") or str(row.get("cpus") or getattr(context, "cpus", ""))
    tasks, per_task = _fields_value(fields, "NumTasks"), _fields_value(fields, "CPUs/Task")
    cpus = (
        t("jobs.details_cpus_tasks").format(cpus=cpu_count, tasks=tasks, per_task=per_task)
        if cpu_count and tasks and per_task else cpu_count or "—"
    )
    alloc_tres = _fields_value(fields, "AllocTRES")
    req_tres = _fields_value(fields, "ReqTRES")
    alloc, req = parse_tres(alloc_tres), parse_tres(req_tres)
    mem = memory_gib(alloc.get("mem") or req.get("mem", ""))
    min_mem = _fields_value(fields, "MinMemoryCPU", "MinMemoryNode")
    memory = mem + (f" ({min_mem} / CPU)" if _fields_value(fields, "MinMemoryCPU") else f" ({min_mem} / node)" if min_mem else "") if mem != "—" else "—"
    gpu = _gpu_value(fields, alloc_tres)
    exit_code = _fields_value(fields, "ExitCode", "DerivedExitCode")
    partition = _fields_value(fields, "Partition") or str(row.get("partition") or getattr(context, "partition", ""))
    partition_qos = " · ".join(x for x in (partition, _fields_value(fields, "QOS")) if x)
    account_user = _fields_value(fields, "Account") or str(getattr(context, "account", ""))
    user = _fields_value(fields, "UserId") or str(getattr(context, "user", ""))
    dependency = _fields_value(fields, "Dependency")
    stdout = _fields_value(fields, "StdOut") or str(getattr(context, "stdout_path", ""))
    stderr = _fields_value(fields, "StdErr") or str(getattr(context, "stderr_path", ""))
    script = _fields_value(fields, "Command") or str(getattr(context, "script_path", ""))
    workdir = _fields_value(fields, "WorkDir") or str(getattr(context, "workdir", ""))
    def r(key, value, action="", hidden=False): return DetailRow(key, f"jobs.details_{key}", _known(value) or "—", action, hidden)
    display_end = _date(ended, now, language)
    if state_upper in {"RUNNING", "COMPLETING"} and estimated_end:
        display_end = f"~{_format_date(estimated_end, language)}"
    sections = (
        DetailSection("overview", "jobs.details_overview", (r("state", state), r("reason", reason), r("exit_code", exit_code), r("partition_qos", partition_qos), r("account", account_user), r("user", user), r("priority_restarts", " · ".join(x for x in (_fields_value(fields, "Priority"), _fields_value(fields, "Restarts")) if x)), r("dependency", dependency, hidden=not dependency))),
        DetailSection("time", "jobs.details_time", (r("submit_time", _date(submit, now, language)), r("eligible_time", _date(eligible, now, language)), r("start_time", _date(started, now, language)), r("end_time", display_end), r("queue_wait", queue_wait), r("time_limit", format_duration(limit_seconds)))),
        DetailSection("resources", "jobs.details_resources", (r("nodes", f"{nodes} · {nodelist}" if nodes and nodelist else nodes or nodelist, "copy_nodes"), r("batch_host", _fields_value(fields, "BatchHost")), r("cpus", cpus), r("memory", memory), r("gpu", gpu, hidden=not gpu), r("requested_tres", req_tres), r("allocated_tres", alloc_tres))),
        DetailSection("files", "jobs.details_files", (r("script_path", script, "open_script"), r("workdir", workdir, "open_folder"), r("stdout_path", stdout, "show_output"), r("stderr_path", "__same_file__" if stderr and stderr == stdout else stderr, "show_output"), r("stdin_path", _fields_value(fields, "StdIn")))),
    )
    rows = list(accounting_rows or ())
    rss = [_known(getattr(item, "max_rss", "")) for item in rows]
    rss = [value for value in rss if value]
    parsed_rss = [(memory_gib(value), value) for value in rss]
    parsed_rss = [(float(rendered.split()[0]), rendered) for rendered, _ in parsed_rss if rendered != "—"]
    max_rss = max(parsed_rss, default=(0.0, ""), key=lambda item: item[0])[1]
    if not max_rss and rss:
        max_rss = max(rss)
    summary = f"{len(rows)}\t{max_rss}" if rows else ""
    updated = now.strftime("%H:%M:%S")
    return JobDetailsViewModel(DetailsHeader(job_id, name, state, updated, kind), progress, pending_reason, sections, tuple((str(k), str(v)) for k, v in fields.items()), summary, "")
