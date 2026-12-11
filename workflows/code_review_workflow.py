"""Antigravity 原生双轴代码评审（Standards + Spec）run_workflow 编排脚本。

在 Antigravity `run_workflow` 中可直接加载并调用：
    report = await execute_in_runtime(globals())
同时暴露纯 Python 可测的 Prompt 构造、确定性去重汇总与 JSON Schema 强校验函数。
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator  # type: ignore[import-untyped]

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_REL_PATH = Path("contracts/schemas/code-review-report.schema.json")
SECURITY_CHECKLIST_REL_PATH = Path("contracts/checklists/security.md")

SEVERITY_RANK: dict[str, int] = {"P0": 0, "P1": 1, "P2": 2}
BLOCKING_SEVERITIES: frozenset[str] = frozenset({"P0", "P1"})

AgentFn = Callable[..., Awaitable[dict[str, Any]]]
ParallelFn = Callable[
    [list[Any], Callable[[Any], Awaitable[Any]]], Awaitable[list[Any]]
]
PhaseFn = Callable[[str], None]
LogFn = Callable[..., None]


def _resolve_root(repo_root: Path | None) -> Path:
    return repo_root.resolve() if repo_root is not None else REPO_ROOT


def load_code_review_schema(repo_root: Path | None = None) -> dict[str, Any]:
    schema_path = _resolve_root(repo_root) / SCHEMA_REL_PATH
    data: dict[str, Any] = json.loads(schema_path.read_text(encoding="utf-8"))
    return data


def build_axis_output_schema(repo_root: Path | None = None) -> dict[str, Any]:
    """复用 contracts/schemas/code-review-report.schema.json 中的 axis_report 定义。"""
    full_schema = load_code_review_schema(repo_root)
    return {
        "$schema": full_schema["$schema"],
        "$ref": "#/$defs/axis_report",
        "$defs": full_schema["$defs"],
    }


def load_security_checklist(repo_root: Path | None = None) -> str:
    checklist_path = _resolve_root(repo_root) / SECURITY_CHECKLIST_REL_PATH
    return checklist_path.read_text(encoding="utf-8").strip()


def build_standards_prompt(
    fixed_point: str,
    *,
    high_risk: bool = False,
    repo_root: Path | None = None,
) -> str:
    """构造 Standards 只读评审子代理 Prompt，自动挂载安全检查清单。"""
    ref = fixed_point.strip()
    if not ref:
        raise ValueError("fixed_point must be a non-empty string")
    checklist = load_security_checklist(repo_root)
    risk_note = (
        "HIGH-RISK CHANGE: enforce every trust-boundary, auth, secret, and data-loss check strictly."
        if high_risk
        else "Standard risk level: check correctness, security baselines, and repo coding standards."
    )
    return (
        f"Standards Code Review since `{ref}` (read-only).\n"
        f"{risk_note}\n"
        "Inspect `git diff` since the fixed point and return findings classified as P0/P1/P2.\n"
        "Use POSIX-style relative file paths and include concrete evidence.\n\n"
        "--- Mounted Security Checklist (contracts/checklists/security.md) ---\n"
        f"{checklist}\n"
    )


def build_spec_prompt(fixed_point: str, spec_source: str) -> str:
    """构造 Spec 只读评审子代理 Prompt。"""
    ref = fixed_point.strip()
    spec = spec_source.strip()
    if not ref:
        raise ValueError("fixed_point must be a non-empty string")
    if not spec:
        raise ValueError("spec_source must be a non-empty string")
    return (
        f"Spec Compliance Review since `{ref}` against `{spec}` (read-only).\n"
        "Verify every requirement, acceptance criterion, and edge case in the spec against the diff.\n"
        "Report missing requirements, behavioral drift, or scope violations as P0/P1/P2 findings.\n"
    )


def _normalize_file_path(raw_path: str) -> str:
    return raw_path.replace("\\", "/").strip()


def _normalize_finding(finding: Mapping[str, Any]) -> dict[str, Any]:
    severity = str(finding["severity"]).strip()
    if severity not in SEVERITY_RANK:
        raise ValueError(f"Unsupported finding severity: {severity!r}")
    file_path = _normalize_file_path(str(finding["file"]))
    line_raw = finding.get("line")
    line = int(line_raw) if isinstance(line_raw, int) else None
    rule = str(finding["rule"]).strip()
    summary = str(finding["summary"]).strip()
    normalized: dict[str, Any] = {
        "severity": severity,
        "file": file_path,
        "line": line,
        "rule": rule,
        "summary": summary,
    }
    evidence = finding.get("evidence")
    if isinstance(evidence, str) and evidence.strip():
        normalized["evidence"] = evidence.strip()
    return normalized


def deduplicate_findings(
    findings: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """按 (file, line, rule) 确定性去重，冲突时保留最高严重级别并确定性排序。"""
    by_key: dict[tuple[str, int | None, str], dict[str, Any]] = {}
    for raw in findings:
        item = _normalize_finding(raw)
        key = (item["file"], item["line"], item["rule"])
        existing = by_key.get(key)
        if existing is None:
            by_key[key] = item
            continue
        if SEVERITY_RANK[item["severity"]] < SEVERITY_RANK[existing["severity"]]:
            if "evidence" not in item and "evidence" in existing:
                item["evidence"] = existing["evidence"]
            by_key[key] = item
        elif (
            SEVERITY_RANK[item["severity"]] == SEVERITY_RANK[existing["severity"]]
            and "evidence" not in existing
            and "evidence" in item
        ):
            existing["evidence"] = item["evidence"]

    return sorted(
        by_key.values(),
        key=lambda f: (
            SEVERITY_RANK[f["severity"]],
            f["file"],
            f["line"] if f["line"] is not None else -1,
            f["rule"],
            f["summary"],
        ),
    )


def _format_finding_brief(finding: Mapping[str, Any]) -> str:
    loc = (
        f"{finding['file']}:{finding['line']}"
        if finding.get("line") is not None
        else str(finding["file"])
    )
    return f"{finding['severity']}: {loc} [{finding['rule']}] {finding['summary']}"


def _normalize_axis(axis: Mapping[str, Any]) -> dict[str, Any]:
    skipped = bool(axis.get("skipped", False))
    skip_reason_raw = axis.get("skip_reason")
    skip_reason = (
        str(skip_reason_raw).strip()
        if isinstance(skip_reason_raw, str) and skip_reason_raw.strip()
        else None
    )
    raw_findings = axis.get("findings", [])
    findings = [] if skipped else deduplicate_findings(raw_findings)
    return {
        "skipped": skipped,
        "skip_reason": skip_reason,
        "findings": findings,
    }


def build_code_review_report(
    *,
    fixed_point: str,
    spec_source: str | None,
    high_risk: bool,
    standards_axis: Mapping[str, Any],
    spec_axis: Mapping[str, Any],
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """汇总双轴评审结果、执行去重统计并强制通过 Schema 校验。"""
    ref = fixed_point.strip()
    if not ref:
        raise ValueError("fixed_point must be a non-empty string")
    norm_spec = (
        spec_source.strip()
        if isinstance(spec_source, str) and spec_source.strip()
        else None
    )

    standards = _normalize_axis(standards_axis)
    spec = _normalize_axis(spec_axis)

    all_findings = deduplicate_findings([*standards["findings"], *spec["findings"]])
    blocking = [f for f in all_findings if f["severity"] in BLOCKING_SEVERITIES]
    non_blocking = [f for f in all_findings if f["severity"] not in BLOCKING_SEVERITIES]

    report: dict[str, Any] = {
        "fixed_point": ref,
        "spec_source": norm_spec,
        "high_risk": bool(high_risk),
        "axes": {
            "standards": standards,
            "spec": spec,
        },
        "summary": {
            "blocking_count": len(blocking),
            "non_blocking_count": len(non_blocking),
            "worst_blocking": _format_finding_brief(blocking[0]) if blocking else None,
        },
        "status": "PASS" if not blocking else "CHANGES_REQUESTED",
    }
    validate_code_review_report(report, repo_root=repo_root)
    return report


def validate_code_review_report(
    report: Mapping[str, Any],
    *,
    repo_root: Path | None = None,
) -> None:
    """按 contracts/schemas/code-review-report.schema.json 强校验并核验语义一致性。"""
    schema = load_code_review_schema(repo_root)
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(dict(report)), key=lambda e: list(e.path))
    if errors:
        first = errors[0]
        path = ".".join(str(p) for p in first.path) or "<root>"
        raise ValueError(
            f"code-review-report schema violation at {path}: {first.message}"
        )

    summary = report["summary"]
    blocking_count = int(summary["blocking_count"])
    status = report["status"]
    expected_status = "PASS" if blocking_count == 0 else "CHANGES_REQUESTED"
    if status != expected_status:
        raise ValueError(
            f"Inconsistent status={status!r} for blocking_count={blocking_count} "
            f"(expected {expected_status!r})"
        )
    if blocking_count > 0 and not summary["worst_blocking"]:
        raise ValueError("worst_blocking must be non-null when blocking_count > 0")
    if blocking_count == 0 and summary["worst_blocking"] is not None:
        raise ValueError("worst_blocking must be null when blocking_count == 0")


async def run_code_review_workflow(
    args: Mapping[str, Any],
    *,
    agent_fn: AgentFn,
    parallel_fn: ParallelFn,
    phase_fn: PhaseFn,
    log_fn: LogFn,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """执行原生双轴代码评审编排：并发调度 Standards 与 Spec 只读子代理并强校验输出。"""
    fixed_point = str(args.get("fixed_point", "")).strip()
    if not fixed_point:
        raise ValueError("args.fixed_point is required")
    spec_source_raw = args.get("spec_source")
    spec_source = (
        str(spec_source_raw).strip()
        if isinstance(spec_source_raw, str) and spec_source_raw.strip()
        else None
    )
    high_risk = bool(args.get("high_risk", False))
    axis_schema = build_axis_output_schema(repo_root)

    phase_fn("Two-Axis Review")
    tasks: list[tuple[str, str, str]] = [
        (
            "standards",
            "Standards Reviewer",
            build_standards_prompt(
                fixed_point, high_risk=high_risk, repo_root=repo_root
            ),
        )
    ]
    if spec_source is not None:
        tasks.append(
            (
                "spec",
                "Spec Reviewer",
                build_spec_prompt(fixed_point, spec_source),
            )
        )

    results = await parallel_fn(
        tasks,
        lambda item: agent_fn(
            item[2],
            schema=axis_schema,
            role=item[1],
            type_name="research",
            workspace="inherit",
        ),
    )
    result_by_axis = {tasks[idx][0]: results[idx] for idx in range(len(tasks))}

    standards_axis = result_by_axis["standards"]
    spec_axis = result_by_axis.get(
        "spec",
        {
            "skipped": True,
            "skip_reason": "No spec_source provided",
            "findings": [],
        },
    )

    phase_fn("Aggregate & Validate")
    report = build_code_review_report(
        fixed_point=fixed_point,
        spec_source=spec_source,
        high_risk=high_risk,
        standards_axis=standards_axis,
        spec_axis=spec_axis,
        repo_root=repo_root,
    )
    log_fn(
        f"Code review finished: status={report['status']}, "
        f"blocking={report['summary']['blocking_count']}, "
        f"non_blocking={report['summary']['non_blocking_count']}"
    )
    return report


async def execute_in_runtime(runtime_globals: Mapping[str, Any]) -> dict[str, Any]:
    """对接 Antigravity `run_workflow` 注入的全局原语执行双轴代码评审。"""
    workspaces = runtime_globals.get("WORKSPACES")
    root = Path(workspaces[0]) if workspaces else REPO_ROOT
    return await run_code_review_workflow(
        runtime_globals["args"],
        agent_fn=runtime_globals["agent"],
        parallel_fn=runtime_globals["parallel"],
        phase_fn=runtime_globals["phase"],
        log_fn=runtime_globals["log"],
        repo_root=root,
    )
