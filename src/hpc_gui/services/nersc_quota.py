from __future__ import annotations

import json
from typing import Any

from hpc_gui.services.quota_contracts import QuotaResult


def parse_nersc_showquota_json(output: str) -> QuotaResult:
    try:
        rows: Any = json.loads(output)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("invalid showquota JSON") from exc
    if not isinstance(rows, list):
        raise ValueError("showquota JSON must be an array")
    matches = [item for item in rows if isinstance(item, dict) and item.get("fs") in ("pscratch", "scratch")]
    if len(matches) != 1:
        raise ValueError("showquota JSON requires one unambiguous scratch row")
    row = matches[0]
    numeric = ("space_used", "space_quota", "inode_used", "inode_quota")
    if any(row.get(key) is not None and (type(row[key]) is not int or row[key] < 0) for key in numeric):
        raise ValueError("showquota JSON contains non-numeric quota values")
    if row.get("space_used") is None:
        raise ValueError("showquota JSON missing space usage")
    return QuotaResult(
        "ok", used_bytes=row.get("space_used"), soft_limit_bytes=row.get("space_quota"),
        used_files=row.get("inode_used"), soft_limit_files=row.get("inode_quota"),
        storage_id="scratch",
    )


def build_nersc_quota_command(_source: dict[str, Any]) -> str:
    return "showquota --json"
