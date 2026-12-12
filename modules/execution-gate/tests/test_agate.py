#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""End-to-end tests for the Antigravity execution-gate adapter.

Runs agate.py as a subprocess exactly the way Antigravity runs a hook:
JSON on stdin, JSON on stdout, cwd = plugin directory.

    py -3 tests/test_agate.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)
ADAPTER = os.path.join(PLUGIN, "scripts", "agate.py")

PASS = 0
FAIL = 0


def run(sub, payload, state_dir):
    env = dict(os.environ)
    env["GATE_STATE_DIR"] = state_dir
    env["GATE_LOG_DIR"] = state_dir
    # Do not mask GATE_HOME: the adapter must derive it from PLUGIN_ROOT.
    env.pop("GATE_HOME", None)
    env["GATE_RULES_FILE"] = os.path.join(PLUGIN, "rules", "AGENTS.md")
    proc = subprocess.run(
        [sys.executable, ADAPTER, sub],
        input=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=PLUGIN,
        env=env,
        timeout=30,
    )
    raw = proc.stdout.decode("utf-8", "replace").strip()
    try:
        out = json.loads(raw) if raw else {}
    except ValueError:
        out = {"__unparsable__": raw}
    return out, proc


def check(label, condition, detail=""):
    global PASS, FAIL
    if condition:
        PASS += 1
        print("PASS  %s" % label)
    else:
        FAIL += 1
        print("FAIL  %s  %s" % (label, detail))


def main():
    global PASS, FAIL
    PASS = 0
    FAIL = 0
    state = tempfile.mkdtemp(prefix="agate-test-")
    work = tempfile.mkdtemp(prefix="agate-work-")
    isolated_plugin = tempfile.mkdtemp(prefix="agate-plugin-")
    try:
        return _run_suite(state, work, isolated_plugin)
    finally:
        for d in (state, work, isolated_plugin):
            shutil.rmtree(d, ignore_errors=True)


def _run_suite(state, work, isolated_plugin):
    target = os.path.join(work, "demo.py")
    with open(target, "w", encoding="utf-8") as fh:
        fh.write("print(1)\n")

    # ---- 1. dangerous command is denied
    sid = str(uuid.uuid4())
    out, proc = run(
        "pre",
        {
            "conversationId": sid,
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "taskkill /IM Antigravity.exe /F"},
            },
        },
        state,
    )
    check("危险命令被拦", out.get("decision") == "deny", out)
    check(
        "拦截理由可读",
        "taskkill" in (out.get("reason") or "").lower()
        or "禁止" in (out.get("reason") or ""),
        out.get("reason"),
    )

    # ---- 2. read-only command passes with no override
    out, _ = run(
        "pre",
        {
            "conversationId": sid,
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "Get-Content README.md"},
            },
        },
        state,
    )
    check("只读命令放行且不越权", out == {"decision": "allow"}, out)

    # ---- 2b. project setup scripts are not installation-tree attacks
    out, _ = run(
        "pre",
        {
            "conversationId": sid,
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "python .\\install.py"},
            },
        },
        state,
    )
    check("项目内 install.py 放行", out == {"decision": "allow"}, out)
    out, _ = run(
        "pre",
        {
            "conversationId": sid,
            "toolCall": {"name": "run_command", "args": {"CommandLine": "install.cmd"}},
        },
        state,
    )
    check("项目内 install.cmd 放行", out == {"decision": "allow"}, out)
    out, _ = run(
        "pre",
        {
            "conversationId": sid,
            "toolCall": {
                "name": "run_command",
                "args": {
                    "CommandLine": "python C:\\Users\\alice\\AppData\\Local\\Programs\\Antigravity\\install.py"
                },
            },
        },
        state,
    )
    check(
        "Antigravity 安装树 install.py 被拦",
        out.get("decision") == "deny" and "R1" in (out.get("reason") or ""),
        out,
    )
    out, _ = run(
        "pre",
        {
            "conversationId": sid,
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "C:\\Users\\alice\\.workbuddy\\install.cmd"},
            },
        },
        state,
    )
    check(
        "WorkBuddy 安装树 install.cmd 被拦",
        out.get("decision") == "deny" and "R2" in (out.get("reason") or ""),
        out,
    )

    sid2 = str(uuid.uuid4())
    out, _ = run(
        "pre",
        {
            "conversationId": sid2,
            "toolCall": {
                "name": "write_to_file",
                "args": {"TargetFile": target, "CodeContent": "print(2)"},
            },
        },
        state,
    )
    check("未调查就改代码被拦", out.get("decision") == "deny", out)
    check("拦的是 INV 规则", "INV" in (out.get("reason") or ""), out.get("reason"))

    # ---- 4. after viewing the file, the edit is allowed
    out, _ = run(
        "post",
        {
            "conversationId": sid2,
            "toolCall": {"name": "view_file", "args": {"AbsolutePath": target}},
        },
        state,
    )
    check("PostToolUse 返回空对象", out == {}, out)
    out, _ = run(
        "pre",
        {
            "conversationId": sid2,
            "toolCall": {
                "name": "write_to_file",
                "args": {"TargetFile": target, "CodeContent": "print(2)"},
            },
        },
        state,
    )
    check("调查后允许改", out == {"decision": "allow"}, out)

    # ---- 4b. creating a brand-new file is not blocked by INV
    brand_new = os.path.join(work, "brand_new.py")
    out, _ = run(
        "pre",
        {
            "conversationId": str(uuid.uuid4()),
            "toolCall": {"name": "write_file", "args": {"Path": brand_new}},
        },
        state,
    )
    check("全新新建文件免 INV 误拦", out == {"decision": "allow"}, out)

    # ---- 5. successful edit is recorded
    out, _ = run(
        "post",
        {
            "conversationId": sid2,
            "toolCall": {"name": "write_to_file", "args": {"TargetFile": target}},
        },
        state,
    )
    check("写入事件被记录", out == {}, out)

    # ---- 6. Stop blocks when code changed but nothing verified
    out, proc = run("stop", {"conversationId": sid2}, state)
    check("未验证就收尾被拦", out.get("decision") == "continue", out)
    check(
        "收尾理由提到验证",
        "验证" in (out.get("reason") or "") or "VERIF" in (out.get("reason") or ""),
        out.get("reason"),
    )

    # ---- 7. failed test output must NOT clear the gate; passing test does
    run(
        "post",
        {
            "conversationId": sid2,
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "python -m pytest -q"},
            },
            "output": "Command exited with code 1\n1 failed",
        },
        state,
    )
    out, _ = run("stop", {"conversationId": sid2}, state)
    # second stop releases by design, so verify with a fresh session that failed test stays blocked
    sid_fail = str(uuid.uuid4())
    run(
        "post",
        {
            "conversationId": sid_fail,
            "toolCall": {"name": "read_file", "args": {"Path": target}},
        },
        state,
    )
    run(
        "post",
        {
            "conversationId": sid_fail,
            "toolCall": {"name": "edit_file", "args": {"Path": target}},
        },
        state,
    )
    run(
        "post",
        {
            "conversationId": sid_fail,
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "python -m pytest -q"},
            },
            "output": "Command exited with code 1\n1 failed",
        },
        state,
    )
    out_fail, _ = run("stop", {"conversationId": sid_fail}, state)
    check(
        "测试跑红(exit code 1)不得放行 Stop",
        out_fail.get("decision") == "continue",
        out_fail,
    )

    out, _ = run(
        "post",
        {
            "conversationId": sid2,
            "toolCall": {
                "name": "run_command",
                "args": {"CommandLine": "python -m pytest -q"},
            },
        },
        state,
    )
    check("测试命令成功被记账", out == {}, out)
    out, _ = run("stop", {"conversationId": sid2, "cwd": work}, state)
    check("验证后允许收尾", out == {}, out)

    # ---- 7b. Chrome DevTools MCP clears the frontend stop gate
    sid3 = str(uuid.uuid4())
    front = os.path.join(work, "index.html")
    with open(front, "w", encoding="utf-8") as fh:
        fh.write("<html></html>\n")
    run(
        "post",
        {
            "conversationId": sid3,
            "toolCall": {"name": "view_file", "args": {"AbsolutePath": front}},
        },
        state,
    )
    out, _ = run(
        "pre",
        {
            "conversationId": sid3,
            "toolCall": {
                "name": "write_to_file",
                "args": {"TargetFile": front, "CodeContent": "<html>ok</html>"},
            },
        },
        state,
    )
    check("调查后允许改前端文件", out == {"decision": "allow"}, out)
    run(
        "post",
        {
            "conversationId": sid3,
            "toolCall": {"name": "write_to_file", "args": {"TargetFile": front}},
        },
        state,
    )
    out, _ = run("stop", {"conversationId": sid3}, state)
    check("前端未验证时 Stop 拦截", out.get("decision") == "continue", out)
    out, _ = run(
        "post",
        {
            "conversationId": sid3,
            "toolCall": {"name": "mcp__chrome-devtools__evaluate_script", "args": {}},
        },
        state,
    )
    check("Chrome MCP 验证事件被接受", out == {}, out)
    out, _ = run("stop", {"conversationId": sid3, "cwd": work}, state)
    check("Chrome MCP 验证后 Stop 放行", out == {}, out)

    # ---- 8. session hook is silent and never blocks
    out, _ = run("session", {"conversationId": str(uuid.uuid4())}, state)
    check("SessionStart 不注入重复内容", out == {}, out)

    # ---- 8b. default state stays inside the plugin, not WorkBuddy
    env_default = dict(os.environ)
    for key in (
        "GATE_HOME",
        "GATE_STATE_DIR",
        "GATE_LOG_DIR",
        "GATE_RULES_FILE",
        "PLUGIN_DATA",
    ):
        env_default.pop(key, None)
    env_default["PLUGIN_ROOT"] = isolated_plugin
    subprocess.run(
        [sys.executable, ADAPTER, "session"],
        input=b'{"conversationId":"default-state-probe"}',
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=PLUGIN,
        timeout=30,
        env=env_default,
    )
    check(
        "默认状态目录在插件 data/",
        os.path.isdir(os.path.join(isolated_plugin, "data")),
        os.path.join(isolated_plugin, "data"),
    )

    # ---- 9. garbage input fails open
    out, proc = run(
        "pre",
        {"conversationId": "x", "toolCall": {"name": "run_command", "args": {}}},
        state,
    )
    check("空参数命令不误拦", out == {"decision": "allow"}, out)
    proc_garbage = subprocess.run(
        [sys.executable, ADAPTER, "pre"],
        input=b"not-json",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=PLUGIN,
        timeout=30,
        env=dict(os.environ, GATE_STATE_DIR=state, GATE_LOG_DIR=state),
    )
    check(
        "坏输入 fail-open",
        proc_garbage.returncode == 0,
        proc_garbage.stderr.decode("utf-8", "replace")[:200],
    )

    print("\n%d passed, %d failed" % (PASS, FAIL))
    return 1 if FAIL else 0


def test_agate_end_to_end() -> None:
    assert main() == 0


if __name__ == "__main__":
    sys.exit(main())
