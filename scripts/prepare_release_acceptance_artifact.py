"""Validate a human-submitted acceptance result against an exact release run."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

from final_acceptance_schema import (
    REQUIRED_COMPATIBILITY_JOBS,
    REQUIRED_PACKAGE_JOBS,
    BUNDLE_MANIFEST_NAME,
    BUNDLE_SCHEMA_ID,
    COMMIT_RE,
    SCHEMA_ID,
    canonical_sha256,
    manual_evidence_bundle_violations,
    manual_evidence_file_violations,
    seal_acceptance_evidence,
    validate_final_acceptance_schema,
)
from package_source_identity import PackageSourceIdentityError, source_fingerprint
from release_artifact_identity import (
    acceptance_identity_violations,
    package_bytes_violations,
    package_set_identity,
)
from release_gate import evaluate_acceptance_result

RELEASE_RUN_NAME = "Release Build"
ROOT = Path(__file__).resolve().parents[1]


def _read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_candidate_run(
    run: object,
    jobs_payload: object,
    *,
    version: str,
    commit: str,
    candidate_run_id: str,
    macos_mode: str,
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
    for name in REQUIRED_PACKAGE_JOBS:
        if by_name.get(name) != ["success"]:
            errors.append(f"candidate Release Build job did not succeed: {name}")
    compatibility = [job for job in jobs if isinstance(job, dict)
                     and str(job.get("name", "")).startswith("AppImage compatibility (")]
    if (len(compatibility) != 3 or
            {job.get("name") for job in compatibility} != set(REQUIRED_COMPATIBILITY_JOBS) or
            any(job.get("conclusion") != "success" for job in compatibility)):
        errors.append("candidate Release Build must pass the Ubuntu/Fedora/openSUSE AppImage matrix")
    verifier = ("Verify signed macOS candidate artifacts" if macos_mode == "signed"
                else "Verify unsigned release inventory")
    other = ("Verify unsigned release inventory" if macos_mode == "signed"
             else "Verify signed macOS candidate artifacts")
    if macos_mode not in {"signed", "unsigned"}:
        errors.append("macos_mode must be signed or unsigned")
    if by_name.get(verifier) != ["success"] or by_name.get(other) != ["skipped"]:
        errors.append(f"candidate Release Build does not match macos_mode={macos_mode}")
    return errors


def validate_manual_evidence_run(
    run: object, *, run_id: str, default_branch: str,
) -> list[str]:
    """Accept evidence bytes only from the dedicated trusted producer workflow."""
    if not isinstance(run, dict):
        return ["manual evidence workflow run must be a JSON object"]
    errors: list[str] = []
    if str(run.get("id", "")) != str(run_id):
        errors.append("manual evidence workflow run ID does not match the selected run")
    if run.get("name") != "Manual V2 Evidence Bundle":
        errors.append("manual evidence must come from the dedicated bundle workflow")
    if str(run.get("path", "")).split("@", 1)[0] != ".github/workflows/manual-v2-evidence.yml":
        errors.append("manual evidence run must come from the dedicated bundle workflow file")
    if run.get("event") != "workflow_dispatch" or run.get("status") != "completed":
        errors.append("manual evidence workflow run must be a completed manual dispatch")
    if run.get("conclusion") != "success":
        errors.append("manual evidence workflow run did not succeed")
    if run.get("head_branch") != default_branch:
        errors.append("manual evidence producer must run from the repository default branch")
    if not COMMIT_RE.fullmatch(str(run.get("head_sha", ""))):
        errors.append("manual evidence producer commit must be a full Git SHA")
    return errors


def _automated_test_evidence(run: dict, jobs_payload: dict, *, commit: str,
                             candidate_run_id: str, input_fingerprint: str,
                             macos_mode: str) -> dict:
    names = set(REQUIRED_PACKAGE_JOBS) | set(REQUIRED_COMPATIBILITY_JOBS)
    names.add("Verify signed macOS candidate artifacts" if macos_mode == "signed"
              else "Verify unsigned release inventory")
    jobs = [
        {"name": job["name"], "conclusion": job.get("conclusion")}
        for job in jobs_payload["jobs"]
        if isinstance(job, dict) and job.get("name") in names
    ]
    jobs.sort(key=lambda item: item["name"])
    evidence = {
        "schema": "github-actions-job-inventory/1",
        "candidate_run_id": str(candidate_run_id),
        "candidate_commit": commit.lower(),
        "package_input_fingerprint": input_fingerprint.lower(),
        "macos_mode": macos_mode,
        "run": {key: run.get(key) for key in
                ("id", "name", "event", "path", "status", "head_sha")},
        "jobs": jobs,
    }
    evidence["evidence_sha256"] = canonical_sha256(evidence)
    return evidence


def prepare_acceptance_artifact(
    result: object,
    manifest: object,
    run: object,
    jobs: object,
    evidence_run: object,
    *,
    version: str,
    commit: str,
    candidate_run_id: str,
    manual_evidence_run_id: str,
    acceptance_run_id: str,
    package_root: Path,
    evidence_root: Path,
    current_package_input_fingerprint: str,
    macos_mode: str,
    submitted_by: str,
    default_branch: str,
) -> tuple[dict | None, list[str]]:
    """Bind validated human acceptance to the candidate's full package set."""
    errors = validate_candidate_run(
        run, jobs, version=version, commit=commit,
        candidate_run_id=candidate_run_id, macos_mode=macos_mode,
    )
    errors.extend(validate_manual_evidence_run(
        evidence_run, run_id=manual_evidence_run_id, default_branch=default_branch,
    ))
    if not re.fullmatch(r"[1-9][0-9]*", str(acceptance_run_id)):
        errors.append("acceptance workflow run ID must be a positive integer")
    try:
        identity = package_set_identity(manifest)
    except ValueError as exc:
        return None, errors + [str(exc)]
    if current_package_input_fingerprint.lower() != identity["package_input_fingerprint"]:
        errors.append("current package-input fingerprint does not match candidate manifest")
    errors.extend(package_bytes_violations(package_root, identity))
    data = dict(result) if isinstance(result, dict) else result
    if isinstance(data, dict):
        for key, expected in (
            ("schema", SCHEMA_ID),
            ("release_version", version),
            ("candidate_commit", commit.lower()),
            ("candidate_release_run_id", str(candidate_run_id)),
            ("manual_evidence_run_id", str(manual_evidence_run_id)),
            ("acceptance_workflow_run_id", str(acceptance_run_id)),
            ("package_input_fingerprint", identity["package_input_fingerprint"]),
            ("package_set_sha256", identity["package_set_sha256"]),
            ("platform_packages", identity["platform_packages"]),
            ("submitted_by", submitted_by),
        ):
            present = data.get(key)
            if present is not None and present != expected:
                errors.append(f"submitted {key} does not match the selected candidate")
            data[key] = expected
        if "automated_test_evidence" in data:
            errors.append("automated_test_evidence is generated from the selected candidate run")
        data["automated_test_evidence"] = _automated_test_evidence(
            run, jobs, commit=commit, candidate_run_id=candidate_run_id,
            input_fingerprint=identity["package_input_fingerprint"],
            macos_mode=macos_mode,
        )
        evidence_head = evidence_run.get("head_sha", "") if isinstance(evidence_run, dict) else ""
        errors.extend(manual_evidence_bundle_violations(
            evidence_root, version=version, producer_commit=str(evidence_head),
        ))
        try:
            bundle_bytes = (evidence_root / BUNDLE_MANIFEST_NAME).read_bytes()
            bundle_manifest = json.loads(bundle_bytes.decode("utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            bundle_manifest = {}
            bundle_bytes = b""
        bundle_summary = {
            "schema": BUNDLE_SCHEMA_ID,
            "workflow_run_id": str(manual_evidence_run_id),
            "producer_commit": str(evidence_head).lower(),
            "source_commit": (
                bundle_manifest.get("source_commit", "")
                if isinstance(bundle_manifest, dict) else ""
            ),
            "manifest_sha256": hashlib.sha256(bundle_bytes).hexdigest() if bundle_bytes else "",
        }
        submitted_bundle = data.get("manual_evidence_bundle")
        if submitted_bundle is not None and submitted_bundle != bundle_summary:
            errors.append("submitted manual_evidence_bundle does not match the selected evidence bundle")
        data["manual_evidence_bundle"] = bundle_summary
        errors.extend(seal_acceptance_evidence(data))
    policy_errors = evaluate_acceptance_result(data)
    if policy_errors:
        errors.append(f"submitted acceptance result failed {len(policy_errors)} release policy check(s)")
    errors.extend(acceptance_identity_violations(
        data, identity, expected_version=version, expected_commit=commit,
    ))
    if isinstance(data, dict):
        errors.extend(validate_final_acceptance_schema(data))
        errors.extend(manual_evidence_file_violations(data, evidence_root))
    return (data if not errors and isinstance(data, dict) else None), errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--candidate-run", type=Path, required=True)
    parser.add_argument("--candidate-jobs", type=Path, required=True)
    parser.add_argument("--manual-evidence-run", type=Path, required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--candidate-run-id", required=True)
    parser.add_argument("--manual-evidence-run-id", required=True)
    parser.add_argument("--acceptance-run-id", required=True)
    parser.add_argument("--package-root", type=Path, required=True)
    parser.add_argument("--evidence-root", type=Path, required=True)
    parser.add_argument("--macos-mode", choices=("signed", "unsigned"), required=True)
    parser.add_argument("--submitted-by", required=True)
    parser.add_argument("--default-branch", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        raw = json.loads(os.environ["FINAL_ACCEPTANCE_JSON"])
        result, errors = prepare_acceptance_artifact(
            raw, _read_json(args.manifest), _read_json(args.candidate_run),
            _read_json(args.candidate_jobs), _read_json(args.manual_evidence_run),
            version=args.version,
            commit=args.commit, candidate_run_id=args.candidate_run_id,
            manual_evidence_run_id=args.manual_evidence_run_id,
            acceptance_run_id=args.acceptance_run_id,
            package_root=args.package_root,
            evidence_root=args.evidence_root,
            current_package_input_fingerprint=source_fingerprint(ROOT, args.commit),
            macos_mode=args.macos_mode,
            submitted_by=args.submitted_by,
            default_branch=args.default_branch,
        )
    except (KeyError, OSError, json.JSONDecodeError, PackageSourceIdentityError) as exc:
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
