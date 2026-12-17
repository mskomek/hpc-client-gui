"""Sanitized structured lifecycle records for file transfers."""

from __future__ import annotations

import logging


_log = logging.getLogger("hpc_gui.transfer")


def log_transfer_event(event: str, item, **fields) -> None:
    """Log opaque item identity and safe scalar lifecycle details only."""
    extras = " ".join(f"{key}={value}" for key, value in fields.items())
    _log.info("transfer.%s item=%s attempt=%d op=%s%s", event, item.item_id,
              item.attempt, item.op, f" {extras}" if extras else "")
