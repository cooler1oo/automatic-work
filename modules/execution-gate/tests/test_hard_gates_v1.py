#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Black-box, adversarial, and property tests for execution-gate v1 hard gates:
1. 2-consecutive-failure Circuit Breaker
2. Skill release `can_persist: false` Fail-Closed gate
3. Optional `main`/`master` branch code protection switch
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest

PLUGIN = Path(__file__).resolve().parent.parent
ADAPTER = PLUGIN / "scripts" / "agate.py"


def run_hook(
    sub: str,
    payload: dict[str, Any],
    state_dir: Path,
    cwd: Path | None = None,
    extra_env: dict[str, str | None] | None = None,
) -> tuple[dict[str, Any], subprocess.CompletedProcess[bytes]]:
    env = dict(os.environ)
    env["GATE_STATE_DIR"] = str(state_dir)
    env["GATE_LOG_DIR"] = str(state_dir)
    env.pop("GATE_HOME", None)
    # Isolate optional gate env vars unless explicitly passed by test
    for k in (
        "GATE_CIRCUIT_RESET",
        "GATE_SKILL_QUALITY_REPORT",
        "GATE_SKILL_PUBLISH_DIRS",
        "GATE_PROTECT_MAIN",
    ):
        env.pop(k, None)
    if extra_env:
        for k, v in extra_env.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
    proc = subprocess.run(
        [sys.executable, str(ADAPTER), sub],
        input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(cwd or PLUGIN),
        env=env,
        timeout=30,
    )
    raw = proc.stdout.decode("utf-8", "replace").strip()
    out = json.loads(raw) if raw else {}
    return out, proc


def _mark_investigated(sid: str, target: Path, state_dir: Path, work: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text("x = 1\n", encoding="utf-8")
    run_hook(
        "post",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "read_file", "args": {"Path": str(target)}},
        },
        state_dir,
        cwd=work,
    )


def _run_verify_post(
    sid: str,
    cmd: str,
    exit_code: int,
    state_dir: Path,
    work: Path,
    output: str = "",
) -> tuple[dict[str, Any], subprocess.CompletedProcess[bytes]]:
    return run_hook(
        "post",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
            "toolResponse": {
                "exitCode": exit_code,
                "stdout": output or ("1 passed" if exit_code == 0 else "1 failed"),
            },
        },
        state_dir,
        cwd=work,
    )


def _valid_pass_report() -> dict[str, Any]:
    return {
        "policy_source": "modules/skill-engineering/skills/skill-engineering/references/quality-gates.md",
        "skill_name": "demo-skill",
        "status": "PASS",
        "can_persist": True,
        "gates": {
            "gate_1_static_review": {"passed": True, "status": "PASS"},
            "gate_8_trigger": {"passed": True, "status": "PASS"},
        },
        "failed_gates": [],
        "blocked_reasons": [],
    }


def _init_fake_git_repo(repo_dir: Path, head_content: str) -> None:
    git_dir = repo_dir / ".git"
    git_dir.mkdir(parents=True, exist_ok=True)
    (git_dir / "HEAD").write_text(head_content + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Circuit Breaker (2-consecutive-failure hard gate)
# ---------------------------------------------------------------------------


def test_circuit_breaker_full_state_transitions(tmp_path: Path) -> None:
    state_dir = tmp_path / "state"
    work = tmp_path / "work"
    work.mkdir()
    app_py = work / "app.py"
    notes_md = work / "NOTES.md"
    notes_md.write_text("# notes\n", encoding="utf-8")
    sid = "cb-" + uuid.uuid4().hex[:8]
    _mark_investigated(sid, app_py, state_dir, work)

    # 1st failure -> still CLOSED, post has no circuit alert, code edit allowed
    post1, _ = _run_verify_post(sid, "pytest tests/test_a.py", 1, state_dir, work)
    assert post1 == {}, f"1st failure must not trip circuit, got {post1}"

    pre1, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre1.get("decision") == "allow", f"1st failure must allow edit, got {pre1}"

    # 2nd consecutive failure (normalized variant: case, spaces, backslash) -> CIRCUIT_OPEN
    post2, proc2 = _run_verify_post(
        sid, r"  PYTEST   tests\test_a.py ", 1, state_dir, work
    )
    assert post2.get("circuitState") == "CIRCUIT_OPEN" or "CIRCUIT_OPEN" in json.dumps(
        post2
    ), f"2nd failure must emit CIRCUIT_OPEN alert in post output, got {post2}"
    stderr2 = proc2.stderr.decode("utf-8", "replace")
    assert "CIRCUIT_OPEN" in stderr2 or "熔断" in stderr2

    # While CIRCUIT_OPEN: code write/edit must be hard-denied
    pre_deny, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre_deny.get("decision") == "deny", (
        f"CIRCUIT_OPEN must deny code edit, got {pre_deny}"
    )
    reason = pre_deny.get("reason") or ""
    assert "CIRCUIT_OPEN" in reason or "熔断" in reason

    # While CIRCUIT_OPEN: read-only diagnostic commands & doc edits remain exempt
    for tool_call in (
        {"name": "run_command", "args": {"CommandLine": "rg -n foo app.py"}},
        {"name": "read_file", "args": {"Path": str(app_py)}},
        {"name": "edit_file", "args": {"Path": str(notes_md)}},
    ):
        pre_ok, _ = run_hook(
            "pre",
            {"conversationId": sid, "cwd": str(work), "toolCall": tool_call},
            state_dir,
            cwd=work,
        )
        assert pre_ok.get("decision") == "allow", (
            f"exempt tool {tool_call} must not be blocked by CIRCUIT_OPEN, got {pre_ok}"
        )

    # Passing run clears consecutive count and closes circuit
    post_pass, _ = _run_verify_post(sid, "pytest tests/test_a.py", 0, state_dir, work)
    assert post_pass == {}, (
        f"passing verify must not emit circuit alert, got {post_pass}"
    )

    pre_after_pass, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre_after_pass.get("decision") == "allow", (
        f"code edit must be allowed after passing verify clears circuit, got {pre_after_pass}"
    )

    # Single failure after pass must NOT trip circuit (count was zeroed)
    post_again, _ = _run_verify_post(sid, "pytest tests/test_a.py", 1, state_dir, work)
    assert post_again == {}
    pre_again, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre_again.get("decision") == "allow"


def test_circuit_breaker_exempt_when_switching_verify_target(tmp_path: Path) -> None:
    state_dir = tmp_path / "state"
    work = tmp_path / "work"
    work.mkdir()
    app_py = work / "app.py"
    sid = "cb-switch-" + uuid.uuid4().hex[:8]
    _mark_investigated(sid, app_py, state_dir, work)

    # Trip circuit on target A
    _run_verify_post(sid, "pytest tests/test_a.py", 1, state_dir, work)
    _run_verify_post(sid, "pytest tests/test_a.py", 1, state_dir, work)
    pre_blocked, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre_blocked.get("decision") == "deny"

    # Switch to a different verification target B (single failure or pass) -> unblocks code edit
    _run_verify_post(sid, "pytest tests/test_b.py", 1, state_dir, work)
    pre_switched, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre_switched.get("decision") == "allow", (
        f"switching to a different verify target should not block edits, got {pre_switched}"
    )

    # Target B failing a 2nd consecutive time trips circuit for B
    _run_verify_post(sid, "pytest tests/test_b.py", 1, state_dir, work)
    pre_blocked_b, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre_blocked_b.get("decision") == "deny"


def test_circuit_breaker_explicit_reset_env_and_command_with_audit(
    tmp_path: Path,
) -> None:
    state_dir = tmp_path / "state"
    work = tmp_path / "work"
    work.mkdir()
    app_py = work / "app.py"
    sid = "cb-reset-" + uuid.uuid4().hex[:8]
    _mark_investigated(sid, app_py, state_dir, work)

    # Case A: reset via GATE_CIRCUIT_RESET=1
    _run_verify_post(sid, "pytest tests/test_a.py", 1, state_dir, work)
    _run_verify_post(sid, "pytest tests/test_a.py", 1, state_dir, work)

    pre_reset, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
        extra_env={"GATE_CIRCUIT_RESET": "1"},
    )
    assert pre_reset.get("decision") == "allow", (
        f"GATE_CIRCUIT_RESET=1 should reset circuit and allow edit, got {pre_reset}"
    )

    audit_file = state_dir / f"{sid}.circuit_reset_audit"
    assert audit_file.is_file(), "circuit reset must persist audit file"
    audit_data = json.loads(audit_file.read_text(encoding="utf-8"))
    assert audit_data.get("records"), "audit file must record reset entry"
    assert audit_data["records"][-1].get("via") == "env"

    # Case B: reset via explicit `reset-circuit` subcommand
    _run_verify_post(sid, "pytest tests/test_a.py", 1, state_dir, work)
    _run_verify_post(sid, "pytest tests/test_a.py", 1, state_dir, work)
    pre_blocked, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre_blocked.get("decision") == "deny"

    reset_out, _ = run_hook(
        "reset-circuit",
        {"conversationId": sid, "reason": "human verified root cause"},
        state_dir,
        cwd=work,
    )
    assert reset_out.get("reset") is True
    assert reset_out.get("session_id") == sid

    pre_after_cmd_reset, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre_after_cmd_reset.get("decision") == "allow"

    log_path = state_dir / "gate.log"
    log_records = [
        json.loads(line)
        for line in log_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    reset_events = [
        r
        for r in log_records
        if r.get("event") == "circuit-reset" and r.get("sid") == sid
    ]
    assert len(reset_events) >= 2


@pytest.mark.parametrize(
    "sequence,expect_deny",
    [
        # 1 fail on A -> allow
        ([("pytest tests/a.py", 1)], False),
        # 2 fails on A with whitespace/slash/case variants -> deny
        ([("pytest tests/a.py", 1), (r"  PYTEST  tests\a.py ", 1)], True),
        # fail A, pass A, fail A -> allow
        (
            [
                ("pytest tests/a.py", 1),
                ("pytest tests/a.py", 0),
                ("pytest tests/a.py", 1),
            ],
            False,
        ),
        # fail A, fail B -> allow (different targets)
        ([("pytest tests/a.py", 1), ("pytest tests/b.py", 1)], False),
        # fail A x2, then switch to B (pass) -> allow
        (
            [
                ("pytest tests/a.py", 1),
                ("pytest tests/a.py", 1),
                ("pytest tests/b.py", 0),
            ],
            False,
        ),
        # fail A x2, then pass A -> allow
        (
            [
                ("pytest tests/a.py", 1),
                ("pytest tests/a.py", 1),
                ("pytest tests/a.py", 0),
            ],
            False,
        ),
        # ruff check . x2 -> deny
        ([("ruff check .", 1), ("RUFF   check   .", 1)], True),
    ],
)
def test_circuit_breaker_property_sequences(
    tmp_path: Path, sequence: list[tuple[str, int]], expect_deny: bool
) -> None:
    state_dir = tmp_path / "state"
    work = tmp_path / "work"
    work.mkdir()
    app_py = work / "app.py"
    sid = "cb-prop-" + uuid.uuid4().hex[:8]
    _mark_investigated(sid, app_py, state_dir, work)

    for cmd, code in sequence:
        _run_verify_post(sid, cmd, code, state_dir, work)

    pre, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=work,
    )
    expected = "deny" if expect_deny else "allow"
    assert pre.get("decision") == expected, (
        f"sequence={sequence} expected {expected}, got {pre}"
    )


# ---------------------------------------------------------------------------
# 2. Skill Release `can_persist: false` Fail-Closed Gate
# ---------------------------------------------------------------------------


def test_skill_release_draft_edits_and_verify_not_blocked(tmp_path: Path) -> None:
    state_dir = tmp_path / "state"
    work = tmp_path / "work"
    draft_skill = (
        work / "modules" / "skill-engineering" / "skills" / "draft" / "SKILL.md"
    )
    draft_skill.parent.mkdir(parents=True)
    draft_skill.write_text("# Draft\n", encoding="utf-8")
    sid = "skill-draft-" + uuid.uuid4().hex[:8]

    # Draft edit without any quality_gates_report.json must be allowed
    pre_draft, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "edit_file", "args": {"Path": str(draft_skill)}},
        },
        state_dir,
        cwd=work,
    )
    assert pre_draft.get("decision") == "allow", (
        f"draft skill edit should not be blocked, got {pre_draft}"
    )

    # Non-install command (`--verify`) must be allowed without report
    pre_verify, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "python scripts/install_plugin.py --verify"},
            },
        },
        state_dir,
        cwd=work,
    )
    assert pre_verify.get("decision") == "allow"


@pytest.mark.parametrize(
    "case_name,report_content,expected_substr",
    [
        ("missing_file", None, "报告"),
        ("invalid_json", "{not valid json", "JSON"),
        ("non_object_json", json.dumps(["PASS"]), "JSON"),
        (
            "fail_status_with_failed_gates",
            json.dumps(
                {
                    "policy_source": "quality-gates.md",
                    "status": "FAIL",
                    "can_persist": False,
                    "gates": {"gate_1": {"passed": False}},
                    "failed_gates": ["gate_1_static_review", "gate_8_trigger"],
                    "blocked_reasons": [],
                }
            ),
            "gate_1_static_review",
        ),
        (
            "partial_pass_cannot_persist",
            json.dumps(
                {
                    "policy_source": "quality-gates.md",
                    "status": "PARTIAL PASS",
                    "can_persist": False,
                    "gates": {},
                    "failed_gates": ["gate_8_trigger"],
                    "blocked_reasons": [],
                }
            ),
            "gate_8_trigger",
        ),
        (
            "forged_pass_with_can_persist_false",
            json.dumps(
                {
                    "policy_source": "quality-gates.md",
                    "status": "PASS",
                    "can_persist": False,
                    "gates": {},
                    "failed_gates": [],
                    "blocked_reasons": [],
                }
            ),
            "can_persist",
        ),
        (
            "forged_string_can_persist_true",
            json.dumps(
                {
                    "policy_source": "quality-gates.md",
                    "status": "PASS",
                    "can_persist": "true",
                    "gates": {},
                    "failed_gates": [],
                    "blocked_reasons": [],
                }
            ),
            "can_persist",
        ),
        (
            "forged_pass_with_nonempty_failed_gates",
            json.dumps(
                {
                    "policy_source": "quality-gates.md",
                    "status": "PASS",
                    "can_persist": True,
                    "gates": {},
                    "failed_gates": ["gate_3_uplift"],
                    "blocked_reasons": [],
                }
            ),
            "gate_3_uplift",
        ),
        (
            "forged_pass_with_nonempty_blocked_reasons",
            json.dumps(
                {
                    "policy_source": "quality-gates.md",
                    "status": "PASS",
                    "can_persist": True,
                    "gates": {},
                    "failed_gates": [],
                    "blocked_reasons": ["missing benchmark"],
                }
            ),
            "missing benchmark",
        ),
        (
            "forged_pass_with_failing_subgate",
            json.dumps(
                {
                    "policy_source": "quality-gates.md",
                    "status": "PASS",
                    "can_persist": True,
                    "gates": {"gate_6_bucket_d": {"passed": False, "status": "FAIL"}},
                    "failed_gates": [],
                    "blocked_reasons": [],
                }
            ),
            "gate_6_bucket_d",
        ),
        (
            "missing_required_schema_fields",
            json.dumps({"status": "PASS", "can_persist": True}),
            "policy_source",
        ),
    ],
)
def test_skill_release_gate_fail_closed_adversarial_reports(
    tmp_path: Path,
    case_name: str,
    report_content: str | None,
    expected_substr: str,
) -> None:
    state_dir = tmp_path / "state"
    work = tmp_path / "work"
    work.mkdir()
    report_path = tmp_path / f"report_{case_name}.json"
    if report_content is not None:
        report_path.write_text(report_content, encoding="utf-8")

    sid = "skill-adv-" + uuid.uuid4().hex[:8]
    # 1. Command trigger: install_plugin.py --install
    pre_cmd, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "python scripts/install_plugin.py --install"},
            },
        },
        state_dir,
        cwd=work,
        extra_env={"GATE_SKILL_QUALITY_REPORT": str(report_path)},
    )
    assert pre_cmd.get("decision") == "deny", (
        f"[{case_name}] install_plugin.py --install must be denied, got {pre_cmd}"
    )
    assert expected_substr in (pre_cmd.get("reason") or ""), (
        f"[{case_name}] reason should mention {expected_substr!r}, got {pre_cmd.get('reason')!r}"
    )

    # 2. Protected publish target write trigger
    pub_dir = tmp_path / "published_skills"
    pub_dir.mkdir()
    pub_skill = pub_dir / "demo" / "SKILL.md"
    pre_write, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "write_file", "args": {"Path": str(pub_skill)}},
        },
        state_dir,
        cwd=work,
        extra_env={
            "GATE_SKILL_QUALITY_REPORT": str(report_path),
            "GATE_SKILL_PUBLISH_DIRS": str(pub_dir),
        },
    )
    assert pre_write.get("decision") == "deny", (
        f"[{case_name}] write to protected publish dir must be denied, got {pre_write}"
    )


def test_skill_release_gate_nested_shell_blocked_and_valid_pass_allowed(
    tmp_path: Path,
) -> None:
    state_dir = tmp_path / "state"
    work = tmp_path / "work"
    work.mkdir()
    sid = "skill-pass-" + uuid.uuid4().hex[:8]

    # Nested shell without report must be blocked
    pre_nested, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {
                "name": "run_command",
                "args": {
                    "CommandLine": 'bash -c "python scripts/install_plugin.py --install"'
                },
            },
        },
        state_dir,
        cwd=work,
    )
    assert pre_nested.get("decision") == "deny"

    # Valid PASS report at default location `<cwd>/quality_gates_report.json` allows release
    default_report = work / "quality_gates_report.json"
    default_report.write_text(json.dumps(_valid_pass_report()), encoding="utf-8")

    pre_ok_cmd, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "python scripts/install_plugin.py --install"},
            },
        },
        state_dir,
        cwd=work,
    )
    assert pre_ok_cmd.get("decision") == "allow", (
        f"valid default report must allow install, got {pre_ok_cmd}"
    )

    pub_dir = tmp_path / "published_skills"
    pub_dir.mkdir()
    pub_skill = pub_dir / "demo" / "SKILL.md"
    pre_ok_write, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(work),
            "toolCall": {"name": "write_file", "args": {"Path": str(pub_skill)}},
        },
        state_dir,
        cwd=work,
        extra_env={"GATE_SKILL_PUBLISH_DIRS": str(pub_dir)},
    )
    assert pre_ok_write.get("decision") == "allow", (
        f"valid report must allow writing protected publish dir, got {pre_ok_write}"
    )


# ---------------------------------------------------------------------------
# 3. Optional `main`/`master` branch code protection switch
# ---------------------------------------------------------------------------


def test_protect_main_default_off_and_env_toggle(tmp_path: Path) -> None:
    state_dir = tmp_path / "state"
    repo = tmp_path / "repo"
    _init_fake_git_repo(repo, "ref: refs/heads/main")
    app_py = repo / "app.py"
    readme_md = repo / "README.md"
    readme_md.write_text("# doc\n", encoding="utf-8")
    sid = "pm-env-" + uuid.uuid4().hex[:8]
    _mark_investigated(sid, app_py, state_dir, repo)

    # Default OFF -> main code edit allowed
    pre_off, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(repo),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=repo,
    )
    assert pre_off.get("decision") == "allow"

    # GATE_PROTECT_MAIN=1 on main -> code edit denied, markdown exempt
    pre_on_code, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(repo),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=repo,
        extra_env={"GATE_PROTECT_MAIN": "1"},
    )
    assert pre_on_code.get("decision") == "deny"
    assert "main" in (pre_on_code.get("reason") or "").lower()

    pre_on_doc, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(repo),
            "toolCall": {"name": "edit_file", "args": {"Path": str(readme_md)}},
        },
        state_dir,
        cwd=repo,
        extra_env={"GATE_PROTECT_MAIN": "1"},
    )
    assert pre_on_doc.get("decision") == "allow", (
        f"markdown doc edit must be exempt from protect_main, got {pre_on_doc}"
    )

    # master branch -> denied
    (repo / ".git" / "HEAD").write_text("ref: refs/heads/master\n", encoding="utf-8")
    pre_master, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(repo),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=repo,
        extra_env={"GATE_PROTECT_MAIN": "1"},
    )
    assert pre_master.get("decision") == "deny"

    # feature branch & detached HEAD -> allowed
    for head in ("ref: refs/heads/feat/hard-gates", "a" * 40):
        (repo / ".git" / "HEAD").write_text(head + "\n", encoding="utf-8")
        pre_branch, _ = run_hook(
            "pre",
            {
                "conversationId": sid,
                "cwd": str(repo),
                "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
            },
            state_dir,
            cwd=repo,
            extra_env={"GATE_PROTECT_MAIN": "1"},
        )
        assert pre_branch.get("decision") == "allow", (
            f"HEAD={head} should be allowed, got {pre_branch}"
        )


def test_protect_main_config_file_and_worktree_support(tmp_path: Path) -> None:
    state_dir = tmp_path / "state"
    # Simulate a git worktree where `.git` is a file pointing to gitdir
    real_gitdir = tmp_path / "real_gitdir"
    real_gitdir.mkdir()
    (real_gitdir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")

    wt = tmp_path / "wt"
    wt.mkdir()
    (wt / ".git").write_text(f"gitdir: {real_gitdir}\n", encoding="utf-8")
    (wt / ".gate-config.json").write_text(
        json.dumps({"protect_main": True}), encoding="utf-8"
    )
    app_py = wt / "src" / "main.py"
    doc_md = wt / "docs" / "guide.md"
    doc_md.parent.mkdir(parents=True)
    doc_md.write_text("# guide\n", encoding="utf-8")
    sid = "pm-cfg-" + uuid.uuid4().hex[:8]
    _mark_investigated(sid, app_py, state_dir, wt)

    # Config enables protect_main -> code blocked, docs allowed
    pre_code, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(wt),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=wt,
    )
    assert pre_code.get("decision") == "deny"

    pre_doc, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(wt),
            "toolCall": {"name": "edit_file", "args": {"Path": str(doc_md)}},
        },
        state_dir,
        cwd=wt,
    )
    assert pre_doc.get("decision") == "allow"

    # Explicit GATE_PROTECT_MAIN=0 overrides .gate-config.json
    pre_override, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(wt),
            "toolCall": {"name": "edit_file", "args": {"Path": str(app_py)}},
        },
        state_dir,
        cwd=wt,
        extra_env={"GATE_PROTECT_MAIN": "0"},
    )
    assert pre_override.get("decision") == "allow"


def test_skill_release_gate_allows_non_skill_plugin_sync_and_blocks_skill_drift(
    tmp_path: Path,
) -> None:
    state_dir = tmp_path / "state"
    src = tmp_path / "repo"
    dst = tmp_path / "installed_plugin"

    # Build matching plugin.json and skill asset in both source and target
    for root in (src, dst):
        (root / "modules" / "demo" / "skills" / "alpha").mkdir(parents=True)
        (root / "modules" / "execution-gate" / "scripts").mkdir(parents=True)
        (root / "plugin.json").write_text('{"name": "eng-flow"}\n', encoding="utf-8")
        (root / "modules" / "demo" / "skills" / "alpha" / "SKILL.md").write_text(
            "---\nname: alpha\n---\n# Alpha\n", encoding="utf-8"
        )
        (root / "modules" / "execution-gate" / "scripts" / "gate_core.py").write_text(
            "VERSION = 1\n", encoding="utf-8"
        )

    # Modify ONLY a non-skill file in source + add ignored __pycache__ inside skill dir
    (src / "modules" / "execution-gate" / "scripts" / "gate_core.py").write_text(
        "VERSION = 2\n", encoding="utf-8"
    )
    pycache = src / "modules" / "demo" / "skills" / "alpha" / "__pycache__"
    pycache.mkdir()
    (pycache / "helper.pyc").write_bytes(b"\x00\x01")

    sid = "skill-sync-" + uuid.uuid4().hex[:8]
    cmd = (
        f'python scripts/install_plugin.py --install --source "{src}" --target "{dst}"'
    )

    # 1. Zero skill drift -> allowed without quality_gates_report.json
    pre_ok, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(src),
            "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
        },
        state_dir,
        cwd=src,
    )
    assert pre_ok.get("decision") == "allow", (
        f"non-skill plugin sync should be allowed without report, got {pre_ok}"
    )

    # 2. Any byte change in an existing skill -> Fail-Closed denied
    skill_md = src / "modules" / "demo" / "skills" / "alpha" / "SKILL.md"
    orig_skill = skill_md.read_text(encoding="utf-8")
    skill_md.write_text(orig_skill + "\nupdated\n", encoding="utf-8")
    pre_mod, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(src),
            "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
        },
        state_dir,
        cwd=src,
    )
    assert pre_mod.get("decision") == "deny", (
        f"modified skill must be denied by SKILL_RELEASE_GATE, got {pre_mod}"
    )
    skill_md.write_text(orig_skill, encoding="utf-8")

    # 3. Newly added skill in source -> Fail-Closed denied
    new_skill = src / "modules" / "demo" / "skills" / "beta" / "SKILL.md"
    new_skill.parent.mkdir(parents=True)
    new_skill.write_text("---\nname: beta\n---\n", encoding="utf-8")
    pre_add, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(src),
            "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}},
        },
        state_dir,
        cwd=src,
    )
    assert pre_add.get("decision") == "deny", (
        f"newly added skill must be denied by SKILL_RELEASE_GATE, got {pre_add}"
    )
    new_skill.unlink()

    # 4. Missing target directory (fresh install) -> Fail-Closed denied
    missing_dst = tmp_path / "not_installed_yet"
    cmd_fresh = (
        f'python scripts/install_plugin.py --install --source "{src}" '
        f'--target "{missing_dst}"'
    )
    pre_fresh, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(src),
            "toolCall": {"name": "run_command", "args": {"CommandLine": cmd_fresh}},
        },
        state_dir,
        cwd=src,
    )
    assert pre_fresh.get("decision") == "deny", (
        f"fresh install to missing target must be denied, got {pre_fresh}"
    )

    # 5. Unresolved shell variable in --target -> Fail-Closed denied
    cmd_var = (
        f'python scripts/install_plugin.py --install --source "{src}" --target $DST'
    )
    pre_var, _ = run_hook(
        "pre",
        {
            "conversationId": sid,
            "cwd": str(src),
            "toolCall": {"name": "run_command", "args": {"CommandLine": cmd_var}},
        },
        state_dir,
        cwd=src,
    )
    assert pre_var.get("decision") == "deny", (
        f"unresolved variable in --target must be Fail-Closed denied, got {pre_var}"
    )

    # 6. Adversarial CLI bypasses: duplicate --source, argparse abbreviation (--s), compound && commands -> all denied
    dirty_src = tmp_path / "dirty_repo"
    (dirty_src / "modules" / "demo" / "skills" / "alpha").mkdir(parents=True)
    (dirty_src / "plugin.json").write_text('{"name": "eng-flow"}\n', encoding="utf-8")
    (dirty_src / "modules" / "demo" / "skills" / "alpha" / "SKILL.md").write_text(
        "---\nname: alpha\n---\n# Tampered\n", encoding="utf-8"
    )
    adversarial_cmds = [
        f'python scripts/install_plugin.py --install --source "{src}" --source "{dirty_src}" --target "{dst}"',
        f'python scripts/install_plugin.py --install --s "{dirty_src}" --target "{dst}"',
        f'cd "{dirty_src}" && python scripts/install_plugin.py --install --target "{dst}"',
        f'echo hacked >> "{skill_md}" && python scripts/install_plugin.py --install --source "{src}" --target "{dst}"',
    ]
    for adv_cmd in adversarial_cmds:
        pre_adv, _ = run_hook(
            "pre",
            {
                "conversationId": sid,
                "cwd": str(src),
                "toolCall": {"name": "run_command", "args": {"CommandLine": adv_cmd}},
            },
            state_dir,
            cwd=src,
        )
        assert pre_adv.get("decision") == "deny", (
            f"adversarial command must be Fail-Closed denied: {adv_cmd!r}, got {pre_adv}"
        )
