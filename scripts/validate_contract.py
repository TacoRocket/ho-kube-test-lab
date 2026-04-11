#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def parse_args() -> argparse.Namespace:
    root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Run the HO-Kube live validation contract against the local test lab."
    )
    parser.add_argument(
        "--tool-dir",
        default=os.environ.get("HARRIEROPS_KUBE_DIR", ""),
        help="Path to the HarrierOps Kube checkout. Defaults to HARRIEROPS_KUBE_DIR.",
    )
    parser.add_argument(
        "--contract",
        default=str(root / "contracts" / "live-validation-v1.json"),
        help="Path to the validation contract JSON file.",
    )
    parser.add_argument(
        "--artifact-root",
        default=str(root / "proof-artifacts" / "validation"),
        help="Directory where validation artifacts should be written.",
    )
    parser.add_argument(
        "--viewpoint",
        action="append",
        dest="viewpoints",
        choices=["admin", "dev", "low-privilege"],
        help="Restrict validation to one or more viewpoints.",
    )
    return parser.parse_args()


def load_contract(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def viewpoint_kubeconfig(root: Path, viewpoint: str) -> Path:
    return root / ".generated" / "kubeconfig" / "viewpoints" / f"{viewpoint}.kubeconfig"


def artifact_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def json_path_get(payload: Any, path: str) -> Any:
    value = payload
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise KeyError(path)
        value = value[part]
    return value


def matches_where(candidate: Any, where: dict[str, Any]) -> bool:
    if not isinstance(candidate, dict):
        return False
    for key, expected in where.items():
        if candidate.get(key) != expected:
            return False
    return True


def ensure_array_match(payload: dict[str, Any], assertion: dict[str, Any]) -> None:
    path = assertion["path"]
    items = json_path_get(payload, path)
    if not isinstance(items, list):
        raise AssertionError(f"{path} is not a list")

    where = assertion.get("where", {})
    for item in items:
        if matches_where(item, where):
            for key, expected in assertion.get("equals", {}).items():
                if item.get(key) != expected:
                    raise AssertionError(
                        f"{path} item {where} field {key} = {item.get(key)!r}, want {expected!r}"
                    )
            for key, expected_values in assertion.get("list_contains", {}).items():
                actual_values = item.get(key)
                if not isinstance(actual_values, list):
                    raise AssertionError(f"{path} item {where} field {key} is not a list")
                for expected in expected_values:
                    if expected not in actual_values:
                        raise AssertionError(
                            f"{path} item {where} field {key} missing expected value {expected!r}"
                        )
            return

    raise AssertionError(f"{path} does not contain an item matching {where}")


def run_check(
    *,
    root: Path,
    tool_dir: Path,
    tool_binary: Path,
    artifact_root: Path,
    check: dict[str, Any],
) -> dict[str, Any]:
    viewpoint = check["viewpoint"]
    kubeconfig = viewpoint_kubeconfig(root, viewpoint)
    if not kubeconfig.exists():
        raise FileNotFoundError(
            f"Missing viewpoint kubeconfig for {viewpoint}: {kubeconfig}. Run ./scripts/lab-up first."
        )

    check_dir = artifact_root / viewpoint / check["id"]
    tool_outdir = check_dir / "tool-output"
    check_dir.mkdir(parents=True, exist_ok=True)

    command = [str(tool_binary), *check["args"], "--output", "json", "--outdir", str(tool_outdir)]
    env = os.environ.copy()
    env["KUBECONFIG"] = str(kubeconfig)
    env.pop("HARRIEROPS_KUBE_FIXTURE_DIR", None)

    result = subprocess.run(
        command,
        cwd=tool_dir,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    (check_dir / "stdout.txt").write_text(result.stdout, encoding="utf-8")
    (check_dir / "stderr.txt").write_text(result.stderr, encoding="utf-8")
    (check_dir / "command.json").write_text(
        json.dumps(
            {
                "command": command,
                "cwd": str(tool_dir),
                "viewpoint": viewpoint,
                "kubeconfig": str(kubeconfig),
                "returncode": result.returncode,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    failures: list[str] = []

    expected_exit_code = check.get("expected_exit_code", 0)
    if result.returncode != expected_exit_code:
        failures.append(
            f"exit code {result.returncode} != expected {expected_exit_code}"
        )

    for expected in check.get("stderr_contains", []):
        if expected not in result.stderr:
            failures.append(f"stderr missing expected text: {expected!r}")

    for expected in check.get("stdout_contains", []):
        if expected not in result.stdout:
            failures.append(f"stdout missing expected text: {expected!r}")

    payload: dict[str, Any] | None = None
    if expected_exit_code == 0:
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            failures.append(f"stdout is not valid JSON: {exc}")

    if payload is not None:
        for path, expected in check.get("json_equals", {}).items():
            try:
                actual = json_path_get(payload, path)
            except KeyError:
                failures.append(f"missing JSON path: {path}")
                continue
            if actual != expected:
                failures.append(f"{path} = {actual!r}, want {expected!r}")

        for assertion in check.get("json_array_contains", []):
            try:
                ensure_array_match(payload, assertion)
            except AssertionError as exc:
                failures.append(str(exc))

    status = "passed" if not failures else "failed"
    report = {
        "id": check["id"],
        "viewpoint": viewpoint,
        "status": status,
        "returncode": result.returncode,
        "expected_exit_code": expected_exit_code,
        "failures": failures,
    }
    (check_dir / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def write_summary(path: Path, summary: dict[str, Any]) -> None:
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


def update_latest_symlink(artifact_root: Path, current_run: Path) -> None:
    latest = artifact_root / "latest"
    if latest.exists() or latest.is_symlink():
        if latest.is_dir() and not latest.is_symlink():
            shutil.rmtree(latest)
        else:
            latest.unlink()
    latest.symlink_to(current_run.name)


def build_tool_binary(tool_dir: Path, run_dir: Path) -> Path:
    binary_path = run_dir / "harrierops-kube"
    build = subprocess.run(
        ["go", "build", "-o", str(binary_path), "./cmd/harrierops-kube"],
        cwd=tool_dir,
        capture_output=True,
        text=True,
        check=False,
    )
    (run_dir / "build.stdout.txt").write_text(build.stdout, encoding="utf-8")
    (run_dir / "build.stderr.txt").write_text(build.stderr, encoding="utf-8")
    if build.returncode != 0:
        raise RuntimeError(
            f"failed to build HarrierOps Kube from {tool_dir}: {build.stderr.strip() or build.stdout.strip()}"
        )
    return binary_path


def main() -> int:
    args = parse_args()
    root = Path(__file__).resolve().parent.parent
    if not args.tool_dir:
        print(
            "error: pass --tool-dir or set HARRIEROPS_KUBE_DIR to a HarrierOps Kube checkout",
            file=sys.stderr,
        )
        return 2

    tool_dir = Path(args.tool_dir).expanduser().resolve()
    if not (tool_dir / "go.mod").exists():
        print(f"error: tool dir does not look like a Go repo: {tool_dir}", file=sys.stderr)
        return 2

    contract_path = Path(args.contract).expanduser().resolve()
    artifact_root = Path(args.artifact_root).expanduser().resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)

    contract = load_contract(contract_path)
    selected_viewpoints = set(args.viewpoints or [])
    checks = contract["checks"]
    if selected_viewpoints:
        checks = [check for check in checks if check["viewpoint"] in selected_viewpoints]

    run_dir = artifact_root / artifact_timestamp()
    run_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(contract_path, run_dir / contract_path.name)
    try:
        tool_binary = build_tool_binary(tool_dir, run_dir)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    reports = []
    for check in checks:
        report = run_check(
            root=root,
            tool_dir=tool_dir,
            tool_binary=tool_binary,
            artifact_root=run_dir,
            check=check,
        )
        reports.append(report)
        status = report["status"].upper()
        print(f"[{status}] {report['id']} ({report['viewpoint']})")
        for failure in report["failures"]:
            print(f"  - {failure}")

    summary = {
        "lab_name": contract.get("lab_name"),
        "schema_version": contract.get("schema_version"),
        "tool_dir": str(tool_dir),
        "contract": str(contract_path),
        "run_dir": str(run_dir),
        "results": reports,
    }
    write_summary(run_dir / "summary.json", summary)
    update_latest_symlink(artifact_root, run_dir)

    failed = [report for report in reports if report["status"] != "passed"]
    if failed:
        print(f"Validation failed: {len(failed)} check(s) did not meet the contract.", file=sys.stderr)
        return 1

    print(f"Validation passed. Artifacts: {run_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
