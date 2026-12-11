"""Antigravity 原生技能工程 P4~P7 评测发布 run_workflow 编排脚本。

串联 P4（validate_skill.py + 独立 Reviewer 子代理 + score_review.py）、
P5（A/B 隔离评测 + aggregate_benchmark.py）与 P7（evaluate_quality_gates.py），
输出并强校验符合 `contracts/schemas/skill-eval-pipeline.schema.json` 的报告供
`execution-gate` 消费。不反向导入 `modules/` 业务代码，仅通过子进程调用脚本。
"""

from __future__ import annotations

import json
import subprocess
import sys
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator  # type: ignore[import-untyped]

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_REL_PATH = Path("contracts/schemas/skill-eval-pipeline.schema.json")
SKILL_SCRIPTS_REL_DIR = Path("modules/skill-engineering/scripts")

REVIEWER_JUDGE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["description", "content"],
    "properties": {
        "description": {
            "type": "object",
            "required": ["scores"],
            "properties": {
                "scores": {
                    "type": "object",
                    "additionalProperties": {"type": "number"},
                },
                "suggestions": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
        },
        "content": {
            "type": "object",
            "required": ["scores"],
            "properties": {
                "scores": {
                    "type": "object",
                    "additionalProperties": {"type": "number"},
                },
                "suggestions": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
        },
    },
}

AB_EVAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["status"],
    "properties": {
        "status": {"type": "string"},
        "output_path": {"type": ["string", "null"]},
    },
}


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str
    stderr: str


CommandRunner = Callable[[list[str], Path], CommandResult]
AgentFn = Callable[..., Awaitable[dict[str, Any]]]
ParallelFn = Callable[
    [list[Any], Callable[[Any], Awaitable[Any]]], Awaitable[list[Any]]
]
PipelineFn = Callable[
    [list[Any], Callable[[Any], Awaitable[Any]]], Awaitable[list[Any]]
]
PhaseFn = Callable[[str], None]
LogFn = Callable[..., None]


def _resolve_root(repo_root: Path | None) -> Path:
    return repo_root.resolve() if repo_root is not None else REPO_ROOT


def _script_path(script_name: str, repo_root: Path | None = None) -> str:
    return (_resolve_root(repo_root) / SKILL_SCRIPTS_REL_DIR / script_name).as_posix()


def _to_posix(value: str | Path) -> str:
    return Path(value).as_posix()


def load_skill_eval_schema(repo_root: Path | None = None) -> dict[str, Any]:
    schema_path = _resolve_root(repo_root) / SCHEMA_REL_PATH
    data: dict[str, Any] = json.loads(schema_path.read_text(encoding="utf-8"))
    return data


def run_subprocess(cmd: list[str], cwd: Path) -> CommandResult:
    completed = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    return CommandResult(
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def build_validate_command(
    skill_dir: str | Path, *, repo_root: Path | None = None
) -> list[str]:
    return [
        sys.executable,
        _script_path("validate_skill.py", repo_root),
        _to_posix(skill_dir),
        "--json",
    ]


def build_score_review_command(
    validation_path: str | Path,
    judge_path: str | Path,
    *,
    rubrics_dir: str | Path | None = None,
    threshold: float = 85.0,
    repo_root: Path | None = None,
) -> list[str]:
    cmd = [
        sys.executable,
        _script_path("score_review.py", repo_root),
        _to_posix(validation_path),
        _to_posix(judge_path),
        "--threshold",
        str(threshold),
    ]
    if rubrics_dir is not None:
        cmd.extend(["--rubrics-dir", _to_posix(rubrics_dir)])
    return cmd


def build_aggregate_command(
    benchmark_dir: str | Path,
    *,
    output_path: str | Path,
    skill_name: str | None = None,
    skill_dir: str | Path | None = None,
    evals_file: str | Path | None = None,
    run_metadata_path: str | Path | None = None,
    candidate_config: str | None = None,
    baseline_config: str | None = None,
    repo_root: Path | None = None,
) -> list[str]:
    cmd = [
        sys.executable,
        _script_path("aggregate_benchmark.py", repo_root),
        _to_posix(benchmark_dir),
        "--output",
        _to_posix(output_path),
    ]
    if skill_name:
        cmd.extend(["--skill-name", skill_name])
    if skill_dir is not None:
        cmd.extend(["--skill-path", _to_posix(skill_dir)])
    if evals_file is not None:
        cmd.extend(["--evals-file", _to_posix(evals_file)])
    if run_metadata_path is not None:
        cmd.extend(["--run-metadata", _to_posix(run_metadata_path)])
    if candidate_config:
        cmd.extend(["--candidate-config", candidate_config])
    if baseline_config:
        cmd.extend(["--baseline-config", baseline_config])
    return cmd


def build_quality_gates_command(
    *,
    review_path: str | Path | None,
    benchmark_path: str | Path | None,
    trigger_eval_path: str | Path | None,
    output_path: str | Path,
    repo_root: Path | None = None,
) -> list[str]:
    cmd = [
        sys.executable,
        _script_path("evaluate_quality_gates.py", repo_root),
        "--output",
        _to_posix(output_path),
    ]
    if review_path is not None:
        cmd.extend(["--review", _to_posix(review_path)])
    if benchmark_path is not None:
        cmd.extend(["--benchmark", _to_posix(benchmark_path)])
    if trigger_eval_path is not None:
        cmd.extend(["--trigger-eval", _to_posix(trigger_eval_path)])
    return cmd


def build_skill_eval_report(
    *,
    skill_name: str,
    skill_dir: str | Path,
    review_score: float | None,
    validation_path: str | Path,
    review_score_path: str | Path,
    benchmark_path: str | Path | None,
    trigger_eval_path: str | Path | None,
    quality_gates_report_path: str | Path,
    status: str,
    can_persist: bool,
    failed_gates: Sequence[str],
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """构造技能评测流水线最终契约报告并强校验（Fail-Closed）。"""
    report: dict[str, Any] = {
        "skill_name": skill_name.strip(),
        "skill_dir": _to_posix(skill_dir),
        "review_score": float(review_score) if review_score is not None else None,
        "artifacts": {
            "validation_path": _to_posix(validation_path),
            "review_score_path": _to_posix(review_score_path),
            "benchmark_path": (
                _to_posix(benchmark_path) if benchmark_path is not None else None
            ),
            "trigger_eval_path": (
                _to_posix(trigger_eval_path) if trigger_eval_path is not None else None
            ),
            "quality_gates_report_path": _to_posix(quality_gates_report_path),
        },
        "status": status,
        "can_persist": bool(can_persist),
        "failed_gates": [str(g) for g in failed_gates],
    }
    validate_skill_eval_report(report, repo_root=repo_root)
    return report


def validate_skill_eval_report(
    report: Mapping[str, Any],
    *,
    repo_root: Path | None = None,
) -> None:
    """按 contracts/schemas/skill-eval-pipeline.schema.json 强校验并防伪造 can_persist。"""
    schema = load_skill_eval_schema(repo_root)
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(dict(report)), key=lambda e: list(e.path))
    if errors:
        first = errors[0]
        path = ".".join(str(p) for p in first.path) or "<root>"
        raise ValueError(
            f"skill-eval-pipeline schema violation at {path}: {first.message}"
        )

    status = report["status"]
    can_persist = report["can_persist"]
    failed_gates = report["failed_gates"]
    if can_persist and (status != "PASS" or len(failed_gates) > 0):
        raise ValueError(
            "Fail-closed violation: can_persist=True requires status='PASS' "
            "and empty failed_gates"
        )
    if status == "PASS" and len(failed_gates) > 0:
        raise ValueError(
            "Inconsistent report: status='PASS' with non-empty failed_gates"
        )


def _parse_json_output(raw: str, label: str) -> dict[str, Any]:
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label} did not produce valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError(f"{label} JSON output must be an object")
    return parsed


def _write_json(path: Path, payload: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


async def run_skill_eval_workflow(
    args: Mapping[str, Any],
    *,
    agent_fn: AgentFn,
    parallel_fn: ParallelFn,
    pipeline_fn: PipelineFn,
    phase_fn: PhaseFn,
    log_fn: LogFn,
    repo_root: Path | None = None,
    command_runner: CommandRunner | None = None,
) -> dict[str, Any]:
    """串联执行 P4、P5、P7 技能评测与发布门禁编排。"""
    root = _resolve_root(repo_root)
    runner = command_runner or run_subprocess

    skill_name = str(args.get("skill_name", "")).strip()
    skill_dir_raw = str(args.get("skill_dir", "")).strip()
    eval_ws_raw = str(args.get("eval_workspace", "")).strip()
    if not skill_name or not skill_dir_raw or not eval_ws_raw:
        raise ValueError(
            "args.skill_name, args.skill_dir, args.eval_workspace are required"
        )

    skill_dir = Path(skill_dir_raw)
    eval_ws = Path(eval_ws_raw)
    eval_ws.mkdir(parents=True, exist_ok=True)

    validation_path = eval_ws / "validation.json"
    judge_path = eval_ws / "judge.json"
    review_score_path = eval_ws / "review_score.json"
    benchmark_path: Path | None = eval_ws / "benchmark.json"
    quality_gates_report_path = eval_ws / "quality_gates_report.json"

    trigger_eval_raw = args.get("trigger_eval_path")
    trigger_eval_path = Path(str(trigger_eval_raw)) if trigger_eval_raw else None
    benchmark_dir_raw = args.get("benchmark_dir")
    benchmark_dir = (
        Path(str(benchmark_dir_raw)) if benchmark_dir_raw else eval_ws / "iteration-1"
    )
    rubrics_dir_raw = args.get("rubrics_dir")
    rubrics_dir = Path(str(rubrics_dir_raw)) if rubrics_dir_raw else None
    evals_file_raw = args.get("evals_file")
    evals_file = Path(str(evals_file_raw)) if evals_file_raw else None
    run_metadata_raw = args.get("run_metadata_path")
    run_metadata_path = Path(str(run_metadata_raw)) if run_metadata_raw else None
    threshold = float(args.get("threshold", 85.0))

    state: dict[str, Any] = {"review_score": None, "benchmark_generated": False}

    async def _run_p4() -> None:
        phase_fn("P4 Static Validation & Independent Review")
        val_cmd = build_validate_command(skill_dir, repo_root=root)
        val_res = runner(val_cmd, root)
        val_data = _parse_json_output(val_res.stdout, "validate_skill.py")
        _write_json(validation_path, val_data)

        reviewer_prompt = (
            f"Independent static rubric review for skill `{skill_name}` at `{skill_dir.as_posix()}`.\n"
            f"Deterministic validation summary: valid={val_data.get('valid')}, "
            f"errors={len(val_data.get('errors', []))}.\n"
            "Score description and content rubric dimensions objectively and return JSON."
        )
        judge_data = await agent_fn(
            reviewer_prompt,
            schema=REVIEWER_JUDGE_SCHEMA,
            role=f"Skill Reviewer ({skill_name})",
            type_name="research",
            workspace="inherit",
        )
        _write_json(judge_path, judge_data)

        score_cmd = build_score_review_command(
            validation_path,
            judge_path,
            rubrics_dir=rubrics_dir,
            threshold=threshold,
            repo_root=root,
        )
        score_res = runner(score_cmd, root)
        score_data = _parse_json_output(score_res.stdout, "score_review.py")
        _write_json(review_score_path, score_data)
        overall = score_data.get("overall_score")
        state["review_score"] = float(overall) if overall is not None else None
        log_fn(f"P4 completed: review_score={state['review_score']}")

    async def _run_p5() -> None:
        nonlocal benchmark_path
        phase_fn("P5 Isolated A/B Benchmark & Aggregation")
        eval_prompts = args.get("eval_prompts")
        if isinstance(eval_prompts, list) and eval_prompts:
            ab_tasks: list[tuple[str, str, str]] = []
            for idx, prompt_text in enumerate(eval_prompts, start=1):
                ab_tasks.append((f"eval-{idx}", "with_skill", str(prompt_text)))
                ab_tasks.append((f"eval-{idx}", "without_skill", str(prompt_text)))

            await parallel_fn(
                ab_tasks,
                lambda item: agent_fn(
                    f"[{item[0]} / {item[1]}] Execute isolated benchmark task for `{skill_name}`: {item[2]}",
                    schema=AB_EVAL_SCHEMA,
                    role=f"A/B Runner {item[0]} {item[1]}",
                    type_name="self",
                    workspace="branch",
                ),
            )

        if benchmark_dir.is_dir():
            assert benchmark_path is not None
            agg_cmd = build_aggregate_command(
                benchmark_dir,
                output_path=benchmark_path,
                skill_name=skill_name,
                skill_dir=skill_dir,
                evals_file=evals_file,
                run_metadata_path=run_metadata_path,
                candidate_config=args.get("candidate_config"),
                baseline_config=args.get("baseline_config"),
                repo_root=root,
            )
            agg_res = runner(agg_cmd, root)
            state["benchmark_generated"] = benchmark_path.exists()
            log_fn(f"P5 completed: aggregate exit={agg_res.returncode}")
        else:
            benchmark_path = None
            log_fn(f"P5 skipped aggregation: benchmark_dir not found ({benchmark_dir})")

    async def _run_p7() -> None:
        phase_fn("P7 Release Quality Gates")
        gate_cmd = build_quality_gates_command(
            review_path=review_score_path,
            benchmark_path=benchmark_path,
            trigger_eval_path=trigger_eval_path,
            output_path=quality_gates_report_path,
            repo_root=root,
        )
        gate_res = runner(gate_cmd, root)
        if quality_gates_report_path.exists():
            gate_data = _parse_json_output(
                quality_gates_report_path.read_text(encoding="utf-8"),
                "quality_gates_report.json",
            )
        else:
            gate_data = _parse_json_output(gate_res.stdout, "evaluate_quality_gates.py")
            _write_json(quality_gates_report_path, gate_data)
        state["gate_data"] = gate_data
        log_fn(
            f"P7 completed: status={gate_data.get('status')}, "
            f"can_persist={gate_data.get('can_persist')}"
        )

    stages: list[Callable[[], Awaitable[None]]] = [_run_p4, _run_p5, _run_p7]
    await pipeline_fn(stages, lambda stage: stage())

    gate_data = state["gate_data"]
    return build_skill_eval_report(
        skill_name=skill_name,
        skill_dir=skill_dir,
        review_score=state["review_score"],
        validation_path=validation_path,
        review_score_path=review_score_path,
        benchmark_path=benchmark_path,
        trigger_eval_path=trigger_eval_path,
        quality_gates_report_path=quality_gates_report_path,
        status=str(gate_data["status"]),
        can_persist=bool(gate_data["can_persist"]),
        failed_gates=gate_data.get("failed_gates", []),
        repo_root=root,
    )


async def execute_in_runtime(runtime_globals: Mapping[str, Any]) -> dict[str, Any]:
    """对接 Antigravity `run_workflow` 注入的全局原语执行技能评测 P4~P7 编排。"""
    workspaces = runtime_globals.get("WORKSPACES")
    root = Path(workspaces[0]) if workspaces else REPO_ROOT
    return await run_skill_eval_workflow(
        runtime_globals["args"],
        agent_fn=runtime_globals["agent"],
        parallel_fn=runtime_globals["parallel"],
        pipeline_fn=runtime_globals["pipeline"],
        phase_fn=runtime_globals["phase"],
        log_fn=runtime_globals["log"],
        repo_root=root,
    )
