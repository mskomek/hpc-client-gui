"""Pure view-model coverage for TRUBA-shaped Slurm detail responses."""

import pytest
from datetime import datetime
from types import SimpleNamespace

from hpc_gui.jobs.details_view_model import build_details_view_model
from hpc_gui.services.parsers import parse_scontrol_fields


NOW = datetime(2026, 12, 10, 11, 8, 31)
FIELDS = {
    "JobId": "12601", "JobName": "sample-job", "UserId": "user01(12601)",
    "Account": "user01", "QOS": "normal", "JobState": "RUNNING", "Reason": "None",
    "Priority": "100", "Restarts": "0", "Dependency": "(null)",
    "RunTime": "01:08:31", "TimeLimit": "04:00:00",
    "SubmitTime": "2026-12-10T09:00:00", "EligibleTime": "2026-12-10T09:05:00",
    "StartTime": "2026-12-10T10:00:00", "EndTime": "2026-12-10T14:00:00",
    "Partition": "debug", "NumNodes": "1", "NumCPUs": "10", "NumTasks": "10",
    "CPUs/Task": "1", "NodeList": "akya3", "BatchHost": "akya3",
    "ReqTRES": "cpu=10,mem=20000M,node=1", "AllocTRES": "cpu=10,mem=20000M,node=1",
    "MinMemoryCPU": "2000M", "TresPerNode": "gres:gpu:1",
    "Command": "/arf/scratch/user01/project/run.slurm",
    "WorkDir": "/arf/scratch/user01/project", "StdOut": "/arf/scratch/user01/project/run.out",
    "StdErr": "/arf/scratch/user01/project/run.out", "StdIn": "N/A", "ExtraMystery": "kept",
}

@pytest.fixture(autouse=True)
def _english_ui():
    from hpc_gui.core.i18n import current_language, set_language
    previous = current_language()
    set_language("en")
    yield
    set_language(previous)


def _vm(fields=FIELDS):
    context = SimpleNamespace(job_id="12601", name="sample-job", language="en")
    return build_details_view_model(fields, {}, context, (), NOW)


def _rows(vm):
    return {row.key: row.value for section in vm.sections for row in section.rows}


def test_running_progress_memory_gpu_and_queue_wait():
    vm = _vm()
    assert vm.progress.percent == 29
    assert vm.progress.ends == "14:00"  # scheduler EndTime, not the local clock
    assert vm.progress.left == "02:51:29"
    values = _rows(vm)
    assert values["end_time"] == "~10 Dec 14:00"
    assert values["queue_wait"] == "01:00:00"
    assert values["memory"] == "19.5 GiB (2000M / CPU)"
    assert values["gpu"] == "GPU × 1"
    assert values["stderr_path"] == "__same_file__"
    assert values["submit_time"] == "10 Dec 09:00"


def test_pending_reason_is_localizable_and_unknown_is_preserved():
    assert _vm({**FIELDS, "JobState": "PENDING", "Reason": "Priority"}).pending_reason == "jobs.details_reason_priority"
    assert _vm({**FIELDS, "JobState": "PENDING", "Reason": "NewSchedulerReason"}).pending_reason == "NewSchedulerReason"


def test_unknown_values_hide_optional_rows_and_render_as_dash():
    vm = _vm({**FIELDS, "Dependency": "(null)", "StdIn": "N/A", "BatchHost": "Unknown", "ExitCode": ""})
    overview = next(section for section in vm.sections if section.key == "overview")
    assert next(row for row in overview.rows if row.key == "dependency").hidden
    values = _rows(vm)
    assert values["stdin_path"] == "—"
    assert values["batch_host"] == "—"
    assert values["exit_code"] == "—"


def test_all_fields_keep_parser_order_and_unknown_keys():
    raw = "JobId=12601 OddField=kept JobState=RUNNING AnotherUnknown=also-kept"
    fields = parse_scontrol_fields(raw)
    assert list(fields.items()) == [("JobId", "12601"), ("OddField", "kept"), ("JobState", "RUNNING"), ("AnotherUnknown", "also-kept")]
    assert _vm(fields).all_fields == tuple(fields.items())


def test_accounting_summary_converts_max_rss_to_gib():
    row = SimpleNamespace(max_rss="4300000K")
    vm = build_details_view_model(FIELDS, {}, SimpleNamespace(language="en"), [row], NOW)
    assert vm.accounting_summary == "1\t4.1 GiB"


def test_finished_job_has_no_progress_and_shows_real_end_time():
    vm = _vm({**FIELDS, "JobState": "COMPLETED", "RunTime": "03:10:00"})
    assert vm.progress is None
    assert _rows(vm)["end_time"] == "10 Dec 14:00"


def test_cpu_breakdown_is_localized():
    assert _rows(_vm())["cpus"] == "10 (10 tasks × 1)"
