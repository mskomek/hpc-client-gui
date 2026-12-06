"""Validate a human-submitted acceptance result against an exact release run."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from release_artifact_identity import acceptance_identity_violations, package_set_identity
from release_gate import evaluate_acceptance_result

RELEASE_RUN_NAME = "Release Build"
REQUIRED_PACKAGE_JOBS = {
    "Validate release version",
    "Linux artifacts (Ubuntu 24.04)",
    "Windows artifacts",
    "macOS arm64 artifacts",
    "macOS x86_64 artifacts",
}


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_candidate_run(
    run: object,
    jobs_payload: object,
    *,
    version: str,
    commit: str,
    candidate_run_id: str,
) -> list[str]:
    """Require a completed release dispatch with successful package verification."""
    errors: list[str] = []
    if not isinstance(run, dict):
        return ["candidate workflow run must be a JSON object"]
    if run.get("name") != RELEASE_RUN_NAME or run.get("event") != "workflow_dispatch":
        errors.append("candidate run must be a manually dispatched Release Build workflow")
    if str(run.get("id", "")) != str(candidate_run_id):
        errors.append("candidate run ID does not match the selected workflow run")
    path = str(run.get("path", "")).split("@", 1)[0]
    if path != ".github/workflows/release.yml":
        errors.append("candidate run must come from .github/workflows/release.yml")
    if run.get("status") != "completed":
        errors.append("candidate Release Build run must be completed")
    if str(run.get("head_sha", "")).lower() != commit.lower():
        errors.append("candidate Release Build run commit does not match the submitted commit")
    if not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", version):
        errors.append("release version must use semantic X.Y.Z format")

    jobs = jobs_payload.get("jobs") if isinstance(jobs_payload, dict) else None
    if not isinstance(jobs, list):
        return errors + ["candidate Release Build run has no jobs inventory"]
    by_name: dict[str, list[object]] = {}
    for job in jobs:
        if isinstance(job, dict) and isinstance(job.get("name"), str):
            by_name.setdefault(job["name"], []).append(job.get("conclusion"))
    for name in sorted(REQUIRED_PACKAGE_JOBS):
        if by_name.get(name) != ["success"]:
            errors.append(f"candidate Release Build job did not succeed: {name}")
    compatibility = [
        job for job in jobs
        if isinstance(job, dict)
        and str(job.get("name", "")).startswith("AppImage compatibility (")
    ]
    if len(compatibility) != 3 or any(job.get("conclusion") != "success" for job in compatibility):
        errors.append("candidate Release Build must pass the Ubuntu/Fedora/openSUSE AppImage matrix")
    verifiers = (
        "Verify unsigned release inventory",
        "Verify signed macOS candidate artifacts",
    )
    if not any(by_name.get(name) == ["success"] for name in verifiers):
        errors.append("candidate Release Build did not pass a release inventory verifier")
    return errors


def prepare_acceptance_artifact(
    result: object,
    manifest: object,
    run: object,
    jobs: object,
    *,
    version: str,
    commit: str,
    candidate_run_id: str,
    acceptance_run_id: str,
) -> tuple[dict | None, list[str]]:
    """Bind validated human acceptance to the candidate's full package set."""
    errors = validate_candidate_run(
        run, jobs, version=version, commit=commit,
        candidate_run_id=candidate_run_id,
    )
    if not re.fullmatch(r"[1-9][0-9]*", str(acceptance_run_id)):
        errors.append("acceptance workflow run ID must be a positive integer")
    try:
        identity = package_set_identity(manifest)
    except ValueError as exc:
        return None, errors + [str(exc)]
    data = dict(result) if isinstance(result, dict) else result
    if isinstance(data, dict):
        for key, expected in (
            ("release_version", version),
            ("candidate_commit", commit.lower()),
            ("candidate_release_run_id", str(candidate_run_id)),
            ("acceptance_workflow_run_id", str(acceptance_run_id)),
        ):
            present = data.get(key)
            if present is not None and str(present).lower() != expected.lower():
                errors.append(f"submitted {key} does not match the selected candidate")
            data[key] = expected
    policy_errors = evaluate_acceptance_result(data)
    if policy_errors:
        errors.append(f"submitted acceptance result failed {len(policy_errors)} release policy check(s)")
    errors.extend(acceptance_identity_violations(
        data, identity, expected_version=version, expected_commit=commit,
    ))
    return (data if not errors and isinstance(data, dict) else None), errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--candidate-run", type=Path, required=True)
    parser.add_argument("--candidate-jobs", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--candidate-run-id", required=True)
    parser.add_argument("--acceptance-run-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        raw = json.loads(os.environ["FINAL_ACCEPTANCE_JSON"])
        result, errors = prepare_acceptance_artifact(
            raw, _read_json(args.manifest), _read_json(args.candidate_run),
            _read_json(args.candidate_jobs), version=args.version,
            commit=args.commit, candidate_run_id=args.candidate_run_id,
            acceptance_run_id=args.acceptance_run_id,
        )
    except (KeyError, OSError, json.JSONDecodeError) as exc:
        print(f"acceptance artifact input is incomplete or invalid: {exc}", file=sys.stderr)
        return 2
    if errors or result is None:
        print("acceptance artifact rejected:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("acceptance artifact validated for the exact release package set")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
