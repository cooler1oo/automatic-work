#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Structural and portability validation for execution-gate/hooks.json."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
HOOKS_FILE = PLUGIN / "hooks.json"
MANIFEST_FILE = PLUGIN / "plugin.json"

ALLOWED_EVENTS = {
    "SessionStart",
    "PreToolUse",
    "PostToolUse",
    "PreInvocation",
    "PostInvocation",
    "Stop",
}
FLAT_EVENTS = {"SessionStart", "PreInvocation", "PostInvocation", "Stop"}
GROUPED_EVENTS = {"PreToolUse", "PostToolUse"}

# Detect hardcoded machine-specific absolute paths (Windows drive letters, Unix home dirs, plugin install paths).
ABSOLUTE_PATH_PATTERNS = (
    re.compile(r"(?:^|[\s\"'])[A-Za-z]:[\\/]"),
    re.compile(r"(?:^|[\s\"'])/(?:Users|home|opt|usr|var|etc)/"),
    re.compile(r"\.gemini[\\/]config[\\/]plugins[\\/]"),
)


def _iter_handlers(hook_bundle: dict) -> list[tuple[str, dict]]:
    handlers: list[tuple[str, dict]] = []
    for event, entries in hook_bundle.items():
        if event in FLAT_EVENTS:
            for item in entries:
                handlers.append((event, item))
        elif event in GROUPED_EVENTS:
            for group in entries:
                for item in group.get("hooks", []):
                    handlers.append((event, item))
    return handlers


def test_hooks_structure_and_lifecycle_events() -> None:
    data = json.loads(HOOKS_FILE.read_text(encoding="utf-8-sig"))
    assert "SessionStart" not in data and "hooks" not in data
    assert list(data.keys()) == ["execution-gate"]

    hook = data["execution-gate"]
    assert set(hook) <= ALLOWED_EVENTS
    assert {"SessionStart", "PreToolUse", "PostToolUse", "Stop"} <= set(hook)
    assert "UserPromptSubmit" not in hook

    for event in FLAT_EVENTS & set(hook):
        assert isinstance(hook[event], list) and hook[event]
        for handler in hook[event]:
            assert isinstance(handler, dict)
            assert isinstance(handler.get("command"), str)

    for event in GROUPED_EVENTS & set(hook):
        assert isinstance(hook[event], list) and hook[event]
        for group in hook[event]:
            assert isinstance(group, dict)
            assert "matcher" in group
            assert isinstance(group.get("hooks"), list) and group["hooks"]
            for handler in group["hooks"]:
                assert isinstance(handler, dict)
                assert isinstance(handler.get("command"), str)


def test_hooks_commands_are_portable_and_scripts_exist() -> None:
    data = json.loads(HOOKS_FILE.read_text(encoding="utf-8-sig"))
    hook = data["execution-gate"]
    handlers = _iter_handlers(hook)
    assert handlers

    for event, handler in handlers:
        cmd = handler["command"]
        for pattern in ABSOLUTE_PATH_PATTERNS:
            assert not pattern.search(cmd), (
                f"{event} command contains hardcoded absolute path: {cmd}"
            )
        assert "AGENTS.md" not in cmd

        tokens = shlex.split(cmd, posix=True)
        assert len(tokens) >= 2, f"{event} command too short: {cmd}"
        assert tokens[0] in {"python", "python3"}, (
            f"{event} must use portable python executable, got: {tokens[0]}"
        )
        script_rel = tokens[1]
        assert not Path(script_rel).is_absolute(), (
            f"{event} script path must be relative to plugin root: {script_rel}"
        )
        assert "\\" not in script_rel, (
            f"{event} script path must use POSIX separators: {script_rel}"
        )
        script_path = (PLUGIN / script_rel).resolve()
        assert script_path.is_file(), (
            f"{event} referenced script does not exist: {script_path}"
        )
        assert script_path.name == "agate.py"


def test_plugin_manifest_and_no_rules_dir() -> None:
    manifest = json.loads(MANIFEST_FILE.read_text(encoding="utf-8-sig"))
    assert manifest.get("name") == "execution-gate"
    assert manifest.get("version")
    assert manifest.get("license") == "MIT"
    assert not (PLUGIN / "rules" / "AGENTS.md").exists()
    assert not (PLUGIN / "rules").is_dir()


def test_hooks_session_command_executes_from_plugin_root(tmp_path: Path) -> None:
    data = json.loads(HOOKS_FILE.read_text(encoding="utf-8-sig"))
    cmd = data["execution-gate"]["SessionStart"][0]["command"]
    tokens = shlex.split(cmd, posix=True)
    # Use the active interpreter for CI portability while keeping the exact script & args from hooks.json.
    env = dict(os.environ, GATE_STATE_DIR=str(tmp_path), GATE_LOG_DIR=str(tmp_path))
    proc = subprocess.run(
        [sys.executable, *tokens[1:]],
        input=b'{"conversationId":"hooks-smoke"}',
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(PLUGIN),
        env=env,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    assert json.loads(proc.stdout.decode("utf-8")) == {}


def test_related_tests_covers_plugin_core_paths() -> None:
    repo_root = PLUGIN.parents[1]
    sys.path.insert(0, str(repo_root / "scripts"))
    import related_tests

    assert {"hooks.json", "plugin.json"} <= related_tests.RUN_ALL_FILES
    assert any(
        "modules/execution-gate/scripts/agate.py".startswith(p)
        for p in related_tests.RUN_ALL_PREFIXES
    )
    assert any(
        "modules/execution-gate/checks/run.py".startswith(p)
        for p in related_tests.RUN_ALL_PREFIXES
    )
