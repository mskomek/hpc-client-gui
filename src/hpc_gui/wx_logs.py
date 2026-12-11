"""wx logs/diagnostics model using the existing bounded redaction services."""

from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from hpc_gui.core.diagnostics import MAX_LOG_LINES, create_diagnostic_bundle
from hpc_gui.core.log_redaction import redact_text

_LOG_TIMESTAMP_PREFIX = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} \| ")
_LOG_RECORD = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) \| "
    r"(?P<level>[A-Z]+) \| [^|]+ \| (?P<message>.*)$"
)
_DIRECT_TIMESTAMP = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) \| (?P<message>.*)$"
)
_SSH_COMMAND = re.compile(r"^SSH\$\s+(?P<command>.+?)\s*$")
_SSH_SUCCESS = re.compile(r"^\[exit=0 duration=(?P<duration>[0-9]+(?:\.[0-9]+)?)s\]$")
_SSH_RESULT = re.compile(r"^\[(?:exit=\d+|timeout\b.*exit=\d+).*$", re.IGNORECASE)
_REDACTION_PLACEHOLDER = re.compile(r"<[a-z][a-z_-]*>")
_SSH_FAMILY = frozenset({"squeue", "sacct", "scontrol", "sinfo", "sstat", "tail", "lssrv"})
_SHELL_OPERATORS = frozenset({";", "&", "&&", "|", "||", ">", ">>", "<", "<<", "2>&1", "2>", "1>"})
_ERROR_TEXT = re.compile(
    r"\b(?:channel open failed|authentication (?:failure|failed|timeout)|"
    r"connection (?:failure|failed|timeout|lost)|timed out|reconnecting|"
    r"traceback \(most recent call last\))\b",
    re.IGNORECASE,
)
_SEVERITY_TEXT = re.compile(r"^\s*(?:WARNING|WARN|ERROR|CRITICAL|FATAL)(?:\b|:)", re.IGNORECASE)


@dataclass(frozen=True)
class LogDisplayEntry:
    """One raw log line or an expandable run of successful polling commands."""

    raw_lines: tuple[str, ...]
    command_family: str | None = None
    command_count: int = 1
    first_timestamp: str | None = None
    last_timestamp: str | None = None
    family_counts: tuple[tuple[str, int], ...] = ()
    polling_commands: tuple["PollingCommandEntry", ...] = ()
    repeat_count: int = 1

    @property
    def is_group(self) -> bool:
        return self.command_family is not None


@dataclass(frozen=True)
class PollingCommandEntry:
    """One distinct redacted command and the raw lines for all its occurrences."""

    command: str
    family: str
    count: int
    min_duration: float
    max_duration: float
    last_timestamp: str | None
    raw_lines: tuple[str, ...]


@dataclass(frozen=True)
class _SuccessfulCommand:
    family: str
    command: str
    duration: float
    raw_lines: tuple[str, ...]
    timestamp: str | None
    end_index: int


def _log_parts(line: str) -> tuple[str | None, str | None, str]:
    content = line.rstrip("\r\n")
    match = _LOG_RECORD.match(content)
    if match:
        return match.group("timestamp"), match.group("level"), match.group("message")
    match = _DIRECT_TIMESTAMP.match(content)
    if match:
        return match.group("timestamp"), None, match.group("message")
    return None, None, content


def _command_family(command: str) -> str | None:
    """Return a supported direct command, rejecting shell composition."""
    # Log redaction writes placeholders such as ``<user>``; they are not
    # shell redirections, so neutralise them before lexing.
    command = _REDACTION_PLACEHOLDER.sub("REDACTED", command)
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|<>")
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError:
        return None
    if not tokens or tokens[0] not in _SSH_FAMILY:
        return None
    if any(
        token in _SHELL_OPERATORS
        or (token and all(character in ";&|<>" for character in token))
        or "$(" in token
        or "`" in token
        for token in tokens
    ):
        return None
    return tokens[0]


def _is_error_record(level: str | None, message: str) -> bool:
    if level and level.upper() in {"WARNING", "WARN", "ERROR", "CRITICAL", "FATAL"}:
        return True
    return bool(
        _SEVERITY_TEXT.match(message)
        or message.lstrip().upper().startswith("STDERR:")
        or _ERROR_TEXT.search(message)
    )


def _successful_command_at(lines: list[str], start: int) -> _SuccessfulCommand | None:
    timestamp, _level, message = _log_parts(lines[start])
    command_match = _SSH_COMMAND.match(message)
    if command_match is None:
        return None
    family = _command_family(command_match.group("command"))
    if family is None:
        return None

    for index in range(start + 1, len(lines)):
        _line_timestamp, level, next_message = _log_parts(lines[index])
        if next_message.startswith("SSH$") or _is_error_record(level, next_message):
            return None
        if _SSH_SUCCESS.fullmatch(next_message.strip()):
            success = _SSH_SUCCESS.fullmatch(next_message.strip())
            return _SuccessfulCommand(
                family,
                command_match.group("command"),
                float(success.group("duration")),
                tuple(lines[start:index + 1]),
                timestamp,
                index,
            )
        if _SSH_RESULT.match(next_message.strip()):
            return None
    return None


def group_repeated_ssh_commands(text: str) -> tuple[LogDisplayEntry, ...]:
    """Group contiguous successful background-polling commands without data loss.

    Command and result records must form an unambiguous, successful pair. Any
    other line, command family, warning, error, timeout, or stderr flushes the
    pending run. Each grouped entry retains every original physical line.
    """
    lines = str(text or "").splitlines(keepends=True)
    entries: list[LogDisplayEntry] = []
    pending: list[_SuccessfulCommand] = []
    ordinary: list[LogDisplayEntry] = []
    redacted_commands: dict[str, str] = {}

    def flush_ordinary() -> None:
        if not ordinary:
            return
        index = 0
        while index < len(ordinary):
            first = ordinary[index]
            first_line = first.raw_lines[0]
            _timestamp, _level, message = _log_parts(first_line)
            key = _LOG_TIMESTAMP_PREFIX.sub("", first_line.rstrip("\r\n"))
            end = index + 1
            if not message.startswith("SSH$") and not _is_error_record(_level, message) and not _SSH_RESULT.match(message.strip()):
                while end < len(ordinary):
                    candidate = ordinary[end]
                    candidate_line = candidate.raw_lines[0]
                    _ts, _lvl, candidate_message = _log_parts(candidate_line)
                    if candidate_message.startswith("SSH$") or _is_error_record(_lvl, candidate_message) or _SSH_RESULT.match(candidate_message.strip()) or _LOG_TIMESTAMP_PREFIX.sub(
                        "", candidate_line.rstrip("\r\n")
                    ) != key:
                        break
                    end += 1
            batch = ordinary[index:end]
            entries.append(
                LogDisplayEntry(
                    raw_lines=tuple(line for item in batch for line in item.raw_lines),
                    repeat_count=len(batch),
                )
            )
            index = end
        ordinary.clear()

    def flush_pending() -> None:
        if len(pending) >= 2:
            counts: dict[str, int] = {}
            commands: dict[str, list[_SuccessfulCommand]] = {}
            for command in pending:
                counts[command.family] = counts.get(command.family, 0) + 1
                commands.setdefault(command.command, []).append(command)
            distinct = tuple(
                PollingCommandEntry(
                    command=command_text,
                    family=items[0].family,
                    count=len(items),
                    min_duration=min(item.duration for item in items),
                    max_duration=max(item.duration for item in items),
                    last_timestamp=items[-1].timestamp,
                    raw_lines=tuple(line for item in items for line in item.raw_lines),
                )
                for command_text, items in commands.items()
            )
            entries.append(
                LogDisplayEntry(
                    raw_lines=tuple(line for command in pending for line in command.raw_lines),
                    command_family=(pending[0].family if len(counts) == 1 else "polling"),
                    command_count=len(pending),
                    first_timestamp=pending[0].timestamp,
                    last_timestamp=pending[-1].timestamp,
                    family_counts=tuple(counts.items()),
                    polling_commands=distinct,
                )
            )
        else:
            for command in pending:
                ordinary.extend(LogDisplayEntry((line,)) for line in command.raw_lines)
        pending.clear()

    index = 0
    while index < len(lines):
        command = _successful_command_at(lines, index)
        if command is None:
            flush_pending()
            ordinary.append(LogDisplayEntry((lines[index],)))
            index += 1
            continue
        flush_ordinary()
        safe_command = redacted_commands.get(command.command)
        if safe_command is None:
            safe_command = redact_text(command.command)
            redacted_commands[command.command] = safe_command
        command = replace(command, command=safe_command)
        pending.append(command)
        index = command.end_index + 1

    flush_pending()
    flush_ordinary()
    return tuple(entries)


def collapse_repeated_log_lines(text: str, summary: str) -> str:
    """Collapse adjacent identical messages while preserving their first line."""
    lines = str(text or "").splitlines(keepends=True)
    collapsed: list[str] = []
    index = 0
    while index < len(lines):
        first = lines[index]
        content = first.rstrip("\r\n")
        key = _LOG_TIMESTAMP_PREFIX.sub("", content)
        end = index + 1
        while end < len(lines):
            next_content = lines[end].rstrip("\r\n")
            if _LOG_TIMESTAMP_PREFIX.sub("", next_content) != key:
                break
            end += 1
        count = end - index
        if count > 1:
            ending = "\n" if first.endswith(("\n", "\r")) else ""
            collapsed.append(f"{content}  [{summary.format(count=count - 1)}]{ending}")
        else:
            collapsed.append(first)
        index = end
    return "".join(collapsed)


class WxLogsModel:
    def __init__(self, log_path: str | Path, *, bundle: Callable[[str], Path] | None = None) -> None:
        self.log_path = Path(log_path)
        self.bundle = bundle or create_diagnostic_bundle
        self.text = ""

    def logs_dir(self) -> Path:
        """Return the actual active log directory for the current runtime.

        Resolved lazily at call time (not cached at construction) so the
        value stays correct after wx reparenting/runtime migration or an
        isolated-config-root switch changes the active log location.
        """
        return Path(self.log_path).expanduser().resolve().parent

    def refresh(self) -> str:
        if not self.log_path.is_file():
            self.text = ""
            return self.text
        lines = self.log_path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        self.text = redact_text("".join(lines[-MAX_LOG_LINES:]))
        return self.text

    def copy_all(self) -> str:
        return self.text

    def collapsed_text(self, summary: str) -> str:
        return collapse_repeated_log_lines(self.text, summary)

    def copy_selection(self, start: int, end: int) -> str:
        return self.text[max(0, start):max(0, end)]

    def export_bundle(self, destination: str) -> Path:
        return self.bundle(destination)


def resolve_active_logs_dir() -> Path:
    """Return the current active log directory (fresh, never cached).

    Evaluated at call time so the result reflects runtime migration and
    isolated-config-root switches instead of a stale construction-time path.
    """
    from hpc_gui.core.logging import log_path as default_log_path

    return Path(default_log_path()).expanduser().resolve().parent


__all__ = [
    "LogDisplayEntry",
    "PollingCommandEntry",
    "WxLogsModel",
    "collapse_repeated_log_lines",
    "group_repeated_ssh_commands",
    "resolve_active_logs_dir",
]
