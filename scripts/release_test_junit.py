"""Prepare immutable JUnit output paths for isolated pytest partitions."""

from __future__ import annotations

import json
from pathlib import Path


def prepare_junit_commands(
    commands: list[tuple[str, ...]], output_dir: Path
) -> list[tuple[str, ...]]:
    """Add unique JUnit destinations and record their exact test commands."""
    root = Path(output_dir).expanduser().resolve()
    if root.exists():
        raise FileExistsError(f"JUnit output directory already exists: {root}")
    root.mkdir(parents=True, exist_ok=False)

    updated: list[tuple[str, ...]] = []
    partitions: list[dict[str, object]] = []
    for command in commands:
        if len(command) < 3 or command[1:3] != ("-m", "pytest"):
            updated.append(command)
            continue

        report_name = f"partition-{len(partitions):04d}.xml"
        report_path = root / report_name
        updated.append((*command, f"--junitxml={report_path}"))
        partitions.append(
            {
                "report": report_name,
                "selector": command[-1],
                "command": list(command),
            }
        )

    manifest = {
        "schema_version": 1,
        "pytest_partition_count": len(partitions),
        "partitions": partitions,
    }
    (root / "junit-manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return updated
