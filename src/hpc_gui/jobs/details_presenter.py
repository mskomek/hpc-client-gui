"""Render pure selected-job detail models into wx controls."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from hpc_gui.core.i18n import current_language, t
from hpc_gui.jobs.details_view_model import build_details_view_model
from hpc_gui.services.ansi_text import strip_ansi


@dataclass
class JobDetailsViewBindings:
    state: dict[str, Any]
    model: Any
    no_selection_panel: Any
    content_panel: Any
    page_sizer: Any
    content_sizer: Any
    summary: Any
    values: dict[str, Any]
    warning: Any
    accounting_table: Any
    accounting_warning: Any
    state_badge: Any = None
    updated: Any = None
    progress: Any = None
    progress_text: Any = None
    pending_reason: Any = None
    all_fields_table: Any = None
    accounting_box: Any = None
    labels: dict[str, Any] | None = None
    raw_output: Any = None


class JobDetailsPresenter:
    """Keep legacy readback controls current and render the full view model."""

    def __init__(self, bindings: JobDetailsViewBindings) -> None:
        self.bindings = bindings
        self.last_view_model = None

    def show_content(self, show: bool) -> None:
        b = self.bindings
        (b.no_selection_panel.Hide if show else b.no_selection_panel.Show)()
        (b.content_panel.Show if show else b.content_panel.Hide)()
        b.page_sizer.Layout()
        page = b.no_selection_panel.GetParent()
        page.Layout()
        page.FitInside()

    def clear_values(self) -> None:
        b = self.bindings
        for control in b.values.values():
            control.SetValue("—")
        b.summary.SetValue("—") if hasattr(b.summary, "SetValue") else b.summary.SetLabel(t("jobs.details_header"))
        b.state["details_parse_error"] = ""
        b.state["all_detail_fields"] = ()
        b.state["raw_output_job_id"] = ""
        b.warning.Hide()
        b.accounting_table.DeleteAllItems()
        b.accounting_warning.Hide()
        if b.progress:
            b.progress.Hide()
            b.progress_text.Hide()
        if b.pending_reason:
            b.pending_reason.Hide()
        if b.all_fields_table:
            b.all_fields_table.DeleteAllItems()
        if b.raw_output:
            b.raw_output.SetValue("")

    def update_summary_header(self) -> None:
        context = self.bindings.model.selected_job_store.context
        parts = [value for value in (context.job_id, context.name) if value]
        if "job_id" in self.bindings.values:
            self.set_field("job_id", context.job_id)
        if "name" in self.bindings.values:
            self.set_field("name", context.name)
        self.bindings.summary.SetValue(context.job_id or "—")

    def set_field(self, field_key: str, value: Any) -> None:
        control = self.bindings.values.get(field_key)
        if control is not None:
            control.SetValue(str(value or "—"))

    def show_parsed_details(self, row: dict[str, str], item: dict[str, Any]) -> None:
        b = self.bindings
        context = b.model.selected_job_store.context
        job_id = str((row or {}).get("job_id") or (item or {}).get("id") or context.job_id or "")
        if job_id and b.state.get("raw_output_job_id") != job_id:
            if b.raw_output:
                b.raw_output.SetValue("")
            b.state["raw_output_job_id"] = job_id
        data = dict(item if isinstance(item, dict) else {})
        data.update({key: value for key, value in (row or {}).items() if value not in (None, "")})
        for key in ("job_id", "name", "state", "partition", "elapsed", "nodes", "cpus", "reason"):
            if key not in data and getattr(context, key, None):
                data[key] = getattr(context, key)
        mapped = {
            "JobId": "job_id", "JobName": "name", "JobState": "state", "Partition": "partition",
            "Elapsed": "elapsed", "RunTime": "elapsed", "NumNodes": "nodes", "NumCPUs": "cpus",
            "Reason": "reason", "WorkDir": "workdir", "StdOut": "stdout_path", "StdErr": "stderr_path",
            "Command": "script_path", "NodeList": "nodelist", "ExitCode": "exit_code", "UserId": "user",
            "TimeLimit": "time_limit", "SubmitTime": "submit_time", "EligibleTime": "eligible_time",
            "StartTime": "start_time", "EndTime": "end_time", "ReqTRES": "requested_tres",
        }
        fields = {key: str(data.get(value, "") or "") for key, value in mapped.items() if data.get(value)}
        self.show_details(fields, row, data)
        metadata = {key: str(data.get(key, "")).strip() for key in (
            "name", "state", "partition", "elapsed", "nodes", "cpus", "reason", "workdir",
            "stdout_path", "stderr_path", "script_path", "nodelist", "exit_code", "failure_reason",
            "user", "script_text", "submit_directory", "workdir_source",
        ) if data.get(key)}
        if metadata:
            b.model.selected_job_store.update(**metadata)
            context = b.model.selected_job_store.context
            b.model.set_output(context.stdout_path, context.stderr_path)

    def show_raw_output(self, result) -> None:
        """Render the exact command stdout and any command failure metadata."""
        control = self.bindings.raw_output
        if control is None:
            return
        text = strip_ansi(str(getattr(result, "stdout", "") or ""))
        stderr = strip_ansi(str(getattr(result, "stderr", "") or ""))
        exit_code = getattr(result, "exit_code", -1)
        if getattr(result, "has_error", False):
            if stderr:
                text += f"\n\n{t('jobs.details_raw_stderr')}\n{stderr}"
            text += f"\n\n{t('jobs.details_raw_exit_code')}: {exit_code}"
        control.SetValue(text)

    def show_details(self, fields: dict[str, str], row: dict[str, Any], core: Any = None) -> None:
        b = self.bindings
        context = b.model.selected_job_store.context
        now = datetime.now().astimezone().replace(tzinfo=None)
        localized_context = _LocalizedContext(context, current_language())
        vm = build_details_view_model(fields, row, localized_context, b.state.get("accounting_rows", ()), now)
        self.last_view_model = vm
        b.state["details_fields"] = dict(fields)
        b.warning.Hide()
        self.set_field("job_id", vm.header.job_id)
        self.set_field("name", vm.header.name)
        if b.state_badge:
            b.state_badge.SetLabel(vm.header.state or "—")
            colors = {"green": "#d8f0df", "amber": "#fff0c2", "red": "#f6dada", "blue": "#dce7f5", "neutral": "#e8e8e8"}
            b.state_badge.SetBackgroundColour(colors[vm.header.state_kind])
        if b.updated:
            b.updated.SetLabel(f"{t('jobs.details_updated')} {vm.header.updated}")
        for section in vm.sections:
            for item in section.rows:
                control = b.values.get(item.key)
                label = (b.labels or {}).get(item.key)
                if control is not None:
                    control.Show(not item.hidden)
                if label is not None:
                    label.Show(not item.hidden)
                value = t("jobs.details_same_file") if item.value == "__same_file__" else item.value
                self.set_field(item.key, value)
                if item.value == "—" and control is not None:
                    control.SetForegroundColour("#888888")
                elif item.key == "stderr_path" and item.value == "__same_file__" and control is not None:
                    control.SetForegroundColour("#777777")
                elif control is not None:
                    control.SetForegroundColour(control.GetParent().GetForegroundColour())
        self.set_field(
            "nodelist",
            fields.get("NodeList") or fields.get("SchedNodeList")
            or getattr(context, "nodelist", "") or "—",
        )
        self.set_field(
            "resources",
            t("jobs.resources_value").format(
                nodes=fields.get("NumNodes", "?") or "?",
                cpus=fields.get("NumCPUs", "?") or "?",
            ),
        )
        self.set_field("elapsed", fields.get("RunTime") or fields.get("Elapsed") or getattr(context, "elapsed", "") or "—")
        self.set_field("partition", fields.get("Partition") or getattr(context, "partition", "") or "—")
        if vm.progress:
            b.progress.SetValue(vm.progress.percent)
            b.progress.Show()
            b.progress_text.SetLabel(t("jobs.details_progress").format(runtime=vm.progress.runtime, limit=vm.progress.limit, percent=vm.progress.percent, ends=vm.progress.ends, left=vm.progress.left))
            b.progress_text.Show()
        else:
            b.progress.Hide()
            b.progress_text.Hide()
        if vm.pending_reason:
            text = t(vm.pending_reason) if vm.pending_reason.startswith("jobs.") else vm.pending_reason
            b.pending_reason.SetLabel(t("jobs.details_pending_reason").format(reason=text))
            b.pending_reason.Show()
        else:
            b.pending_reason.Hide()
        b.state["all_detail_fields"] = vm.all_fields
        b.state["detail_labels"] = b.labels or {}
        if b.all_fields_table:
            b.all_fields_table.DeleteAllItems()
            for key, value in vm.all_fields:
                index = b.all_fields_table.InsertItem(b.all_fields_table.GetItemCount(), key)
                b.all_fields_table.SetItem(index, 1, value)
        b.summary.SetValue(vm.header.job_id or "—")
        if b.accounting_box and vm.accounting_summary:
            count, _, rss = vm.accounting_summary.partition("\t")
            summary = t("jobs.details_accounting_summary").format(count=count)
            if rss:
                summary += f" · {t('jobs.details_accounting_max_rss').format(rss=rss)}"
            b.accounting_box.SetLabel(f"{t('jobs.details_accounting')} · {summary}")
        b.content_sizer.Layout()
        b.page_sizer.Layout()
        page = b.no_selection_panel.GetParent()
        page.Layout()
        page.FitInside()


class _LocalizedContext:
    def __init__(self, context, language):
        self._context = context
        self.language = language

    def __getattr__(self, name):
        return getattr(self._context, name, "")
