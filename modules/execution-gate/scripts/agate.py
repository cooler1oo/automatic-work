#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Antigravity hook adapter for the WorkBuddy execution gate.

Antigravity speaks:  {"conversationId", "toolCall": {"name", "args"}, ...}
WorkBuddy gate speaks: {"session_id", "tool_name", "tool_input", ...}

This adapter translates in both directions so gate_core.py runs unchanged.
Standard library only. Fail-open: any internal error exits 0 with no decision.
"""

import io
import json
import os
import re
import sys
from typing import Any
import contextlib

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN_ROOT = os.environ.get("PLUGIN_ROOT") or os.path.dirname(HERE)
DATA_DIR = os.environ.get("PLUGIN_DATA") or os.path.join(PLUGIN_ROOT, "data")

# gate_core imports these at module load; keep GATE_HOME at plugin root.
os.environ.setdefault("GATE_HOME", PLUGIN_ROOT)
os.environ.setdefault("GATE_STATE_DIR", DATA_DIR)
os.environ.setdefault("GATE_LOG_DIR", DATA_DIR)

sys.path.insert(0, HERE)
import gate_core  # noqa: E402

_CAPTURE: dict[str, Any] = {}


def _capture(obj, ascii_only=True):
    """Replace gate_core.write_json: keep the decision instead of printing it."""
    _CAPTURE.clear()
    _CAPTURE.update(obj)


gate_core.write_json = _capture

# Antigravity tool name -> gate tool name
TOOL_MAP = {
    "run_command": "PowerShell",
    "view_file": "Read",
    "read_file": "Read",
    "write_to_file": "Write",
    "write_file": "Write",
    "replace_file_content": "Edit",
    "edit_file": "Edit",
    "multi_replace_file_content": "MultiEdit",
    "grep_search": "Grep",
    "list_dir": "Glob",
    "mcp_agy-dart_fast_read_slices": "Read",
    "mcp_agy-dart_fast_batch_search": "Grep",
    "mcp_agy-dart_fast_apply_edits": "MultiEdit",
    "mcp_agy-dart_fast_run_checks": "PowerShell",
}


def _tool(inp):
    call = inp.get("toolCall") or {}
    name = str(call.get("name") or "")
    return name, (call.get("args") or {})


def _first(args, keys):
    for key in keys:
        value = args.get(key)
        if value not in (None, ""):
            return str(value)
    return ""


def _is_abs_like(path):
    s = str(path or "").replace("\\", "/")
    return (
        os.path.isabs(path)
        or s.startswith("/")
        or (len(s) >= 2 and s[0].isalpha() and s[1] == ":")
    )


def _tool_input(name, args):
    """Normalise Antigravity's PascalCase args into gate's snake_case keys."""
    out = {}
    command = _first(args, ("CommandLine", "command", "Command"))
    if command:
        out["command"] = command
    elif name == "mcp_agy-dart_fast_run_checks" and isinstance(
        args.get("commands"), list
    ):
        cmds = [
            str(c.get("command") or "")
            for c in args["commands"]
            if isinstance(c, dict) and c.get("command")
        ]
        if cmds:
            out["command"] = " && ".join(cmds)

    path = _first(
        args, ("Path", "AbsolutePath", "TargetFile", "FilePath", "path", "file_path")
    )
    if path:
        out["file_path"] = path
    elif name == "mcp_agy-dart_fast_apply_edits" and isinstance(
        args.get("edits"), list
    ):
        cwd = str(args.get("cwd") or "")
        paths = []
        for item in args["edits"]:
            if isinstance(item, dict) and item.get("path"):
                p = str(item["path"])
                if cwd and not _is_abs_like(p):
                    p = os.path.join(cwd, p)
                paths.append(p)
        if paths:
            out["file_path"] = paths[0]
            out["file_paths"] = paths
    elif name == "mcp_agy-dart_fast_read_slices":
        cwd = str(args.get("cwd") or "")
        paths = []
        for key in ("outlines", "lineRanges"):
            vals = args.get(key)
            if isinstance(vals, list):
                for v in vals:
                    p = re.sub(r":\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*$", "", str(v).strip())
                    if p:
                        paths.append(
                            os.path.join(cwd, p) if cwd and not _is_abs_like(p) else p
                        )
        if isinstance(args.get("slices"), list):
            for s in args["slices"]:
                if isinstance(s, dict) and s.get("path"):
                    p = str(s["path"]).strip()
                    paths.append(
                        os.path.join(cwd, p) if cwd and not _is_abs_like(p) else p
                    )
        if paths:
            out["file_path"] = paths[0]
            out["file_paths"] = paths

    search_path = _first(args, ("SearchPath", "DirectoryPath", "search_path", "cwd"))
    if search_path:
        out["path"] = search_path
    query = _first(args, ("Query", "Pattern", "pattern"))
    if query:
        out["pattern"] = query
    return out


def _session(inp):
    return str(inp.get("conversationId") or inp.get("sessionId") or "antigravity")


def _payload(inp, event):
    name, args = _tool(inp)
    mapped = TOOL_MAP.get(name, name)
    if (
        name == "invoke_subagent"
        and str(args.get("TypeName") or "").lower() == "browser"
    ):
        mapped = "BrowserVerify"
    return {
        "session_id": _session(inp),
        "tool_name": mapped,
        "tool_input": _tool_input(name, args),
        "hook_event_name": event,
        "cwd": inp.get("cwd") or (inp.get("workspacePaths") or [""])[0],
    }


def emit(obj):
    data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is None:
        sys.stdout.write(data.decode("utf-8"))
        sys.stdout.flush()
        return
    buffer.write(data)
    buffer.flush()


def _pass_decision():
    """Allow explicitly when the gate has no opinion.

    Antigravity's PreToolUse contract requires a ``decision`` key; an empty
    ``{}`` is treated by current builds as a pre-tool denial with an empty
    reason, which masks any later hook in the chain.
    """
    mode = os.environ.get("AGATE_PASS_DECISION", "").strip()
    if mode in ("allow", "ask", "deny", "force_ask"):
        return {"decision": mode}
    return {"decision": "allow"}


def _call(fn, *args):
    """Run a gate command, capturing stderr and swallowing SystemExit."""
    buf = io.StringIO()
    code = 0
    with contextlib.redirect_stderr(buf):
        try:
            fn(*args)
        except SystemExit as exc:
            try:
                code = int(exc.code or 0)
            except (TypeError, ValueError):
                code = 1
        except Exception as exc:  # noqa: BLE001  # fail-open
            code = 0
            buf.write("adapter-error: %r" % (exc,))
    return code, buf.getvalue()


def do_session(inp):
    sid = _session(inp)
    _call(gate_core.clear_session, sid)
    _call(gate_core.cleanup)
    _call(gate_core.heartbeat, sid)
    emit({})


def do_pre(inp):
    payload = _payload(inp, "PreToolUse")
    _call(gate_core.cmd_pre, payload)
    decision = _CAPTURE.get("hookSpecificOutput") or {}
    if decision.get("permissionDecision") == "deny":
        emit(
            {
                "decision": "deny",
                "reason": decision.get("permissionDecisionReason")
                or "execution gate: blocked",
            }
        )
        return
    # No opinion: let Antigravity keep its normal permission flow.
    emit(_pass_decision())


def _raw_response(inp):
    return (
        inp.get("toolResponse")
        or inp.get("tool_response")
        or inp.get("response")
        or inp.get("output")
    )


def _extract_output_text(inp):
    resp = _raw_response(inp)
    if isinstance(resp, dict):
        parts = []
        for k in ("output", "stdout", "stderr", "text", "content"):
            val = resp.get(k)
            if val:
                parts.append(str(val))
        return "\n".join(parts)
    return str(resp or "")


def _extract_failed_exit(inp):
    """从 PostToolUse 载荷里尽量识别非 0 退出码，防止测试跑红却被当成验证通过。"""
    resp = _raw_response(inp)
    if isinstance(resp, dict):
        for k in ("exit_code", "exitCode", "code"):
            if k in resp:
                try:
                    c = int(resp[k])
                    if c != 0:
                        return c
                except (TypeError, ValueError):
                    pass
        if resp.get("is_error") is True or resp.get("error"):
            return 1
    text = _extract_output_text(inp)
    m = re.search(r"Command exited with code\s+([1-9]\d*)", text)
    if m:
        return int(m.group(1))
    if re.search(r"(?m)^\s*##\s*\[FAIL", text) or re.search(
        r"\bChecks:\s*\d+/\d+\s+passed,\s*[1-9]\d*\s+failed\b", text, re.IGNORECASE
    ):
        return 1
    return 0


def do_post(inp):
    payload = _payload(inp, "PostToolUse")
    error = inp.get("error") or inp.get("toolError") or ""
    failed_code = _extract_failed_exit(inp)
    out_text = _extract_output_text(inp)[:8192]
    if error or failed_code:
        payload["hook_event_name"] = "PostToolUseFailure"
        payload["tool_response"] = {
            "error": str(error or ("exit_code=%d" % failed_code))[:400],
            "exit_code": failed_code or 1,
            "output": out_text,
        }
        ok = False
    else:
        raw_resp = _raw_response(inp)
        if isinstance(raw_resp, dict):
            resp_obj = dict(raw_resp)
            resp_obj.setdefault("exit_code", 0)
            resp_obj.setdefault("output", out_text)
            payload["tool_response"] = resp_obj
        else:
            payload["tool_response"] = {"exit_code": 0, "output": out_text}
        ok = True
    _CAPTURE.clear()
    _code, err = _call(gate_core.cmd_post, payload, ok)
    if err.strip():
        sys.stderr.write(err.strip() + "\n")
        sys.stderr.flush()
    emit(dict(_CAPTURE) if _CAPTURE else {})


def do_reset_circuit(inp):
    sid = _session(inp)
    reason = str(inp.get("reason") or "")
    result = gate_core.reset_circuit(sid, via="command", reason=reason)
    emit(result)


def do_stop(inp):
    cwd = inp.get("cwd") or (inp.get("workspacePaths") or [""])[0]
    payload = {"session_id": _session(inp), "hook_event_name": "Stop", "cwd": cwd}
    code, err = _call(gate_core.cmd_stop, payload)
    if code == 2:
        reason = err.strip() or "execution gate: verification is missing"
        emit({"decision": "continue", "reason": reason})
        return
    # _call captures stderr, including non-blocking hints; keep exit code 0.
    if err.strip():
        sys.stderr.write("[gate] " + err.strip() + "\n")
        sys.stderr.flush()
    emit({})


def main(argv):
    sub = argv[1] if len(argv) > 1 else ""
    raw = b""
    try:
        raw = sys.stdin.buffer.read()
    except OSError:
        raw = b""
    inp = {}
    if raw.strip():
        try:
            inp = json.loads(raw.decode("utf-8-sig", "replace"))
        except (ValueError, UnicodeDecodeError):
            inp = {}
    if not isinstance(inp, dict):
        inp = {}

    if sub == "session":
        do_session(inp)
    elif sub == "pre":
        do_pre(inp)
    elif sub == "post":
        do_post(inp)
    elif sub == "stop":
        do_stop(inp)
    elif sub == "reset-circuit":
        do_reset_circuit(inp)
    else:
        emit({})
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        # fail-open: a broken gate must never block a session
        sys.exit(0)
