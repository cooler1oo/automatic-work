"""零依赖 TS/JS 双轨通用守卫（Dual-Track Universal Guard）。

轨道 A（原文扫描）：检出高危密钥泄露与禁止暂存的 .env 文件。
轨道 B（词法剥离扫描）：剥离注释与字符串（保留行号、正则字面量与模板插值），
检出 @ts-ignore、无说明 as any、空 catch {}、debugger; 与前端越权导入 Node 服务端模块。
"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Sequence
from pathlib import Path, PurePosixPath

from .arch import Violation

TS_JS_EXTS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}

ENV_TEMPLATE_NAMES = {
    ".env.example",
    ".env.sample",
    ".env.template",
    ".env.dist",
    ".env.defaults",
    ".env.schema",
}

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("OpenAI Key", re.compile(r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}\b")),
    (
        "GitHub Token",
        re.compile(r"\b(?:gh[pous]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b"),
    ),
    ("AWS Access Key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("Slack Token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    (
        "Private Key",
        re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----"),
    ),
)

PLACEHOLDER_RE = re.compile(
    r"(?:EXAMPLE|PLACEHOLDER|YOUR_|DUMMY|FAKE|TEST_KEY|REPLACE_ME|XXXX|00000000|\*{4,})",
    re.IGNORECASE,
)

_REGEX_PRECEDING_KEYWORDS = frozenset(
    {
        "return",
        "throw",
        "case",
        "in",
        "of",
        "instanceof",
        "typeof",
        "void",
        "delete",
        "new",
        "yield",
        "await",
        "else",
        "do",
    }
)


def _is_ident_start(ch: str) -> bool:
    return ch.isalpha() or ch in ("_", "$")


def _is_ident_part(ch: str) -> bool:
    return ch.isalnum() or ch in ("_", "$")


def _lex_ts_js(
    source: str,
    *,
    strip_strings: bool = True,
    strings_out: list[tuple[int, str]] | None = None,
) -> tuple[str, list[tuple[int, str]]]:
    """纯 Python 轻量 TS/JS 词法器。

    返回 `(stripped_code, comments)`：
    - `stripped_code` 严格保留行号（所有换行符原样保留），剥离注释，
      按 `strip_strings` 决定是否剥离字符串/模板静态文本内容；
      正确识别正则字面量与模板插值 `${...}`（支持嵌套）。
    - `comments` 为 `(start_line, comment_text)` 列表，供 `@ts-ignore` 等注释指令检查使用。
    - 若传入 `strings_out`，则额外收集 `(start_line, literal_text)` 供 SQL 等静态字符串规则使用。
    """
    out: list[str] = []
    comments: list[tuple[int, str]] = []
    n = len(source)
    i = 0
    line = 1
    can_start_regex = True
    # 栈记录模板插值内部的大括号嵌套深度；非空表示当前处于模板插值表达式中
    template_brace_stack: list[int] = []
    # 栈记录嵌套模板字符串的 (start_line, 静态文本片段列表)
    template_text_stack: list[tuple[int, list[str]]] = []
    in_template_text = False

    def emit_blank(ch: str) -> None:
        out.append("\n" if ch == "\n" else " ")

    while i < n:
        ch = source[i]

        if in_template_text:
            if ch == "\\" and i + 1 < n:
                nxt = source[i + 1]
                if strings_out is not None and template_text_stack:
                    template_text_stack[-1][1].append(ch + nxt)
                if strip_strings:
                    emit_blank(ch)
                    emit_blank(nxt)
                else:
                    out.append(ch)
                    out.append(nxt)
                if nxt == "\n":
                    line += 1
                i += 2
                continue
            if ch == "`":
                out.append("`")
                in_template_text = False
                can_start_regex = False
                if strings_out is not None and template_text_stack:
                    tpl_line, parts = template_text_stack.pop()
                    strings_out.append((tpl_line, "".join(parts)))
                i += 1
                continue
            if ch == "$" and i + 1 < n and source[i + 1] == "{":
                out.append("${")
                in_template_text = False
                template_brace_stack.append(0)
                if strings_out is not None and template_text_stack:
                    template_text_stack[-1][1].append(" ")
                can_start_regex = True
                i += 2
                continue
            if strings_out is not None and template_text_stack:
                template_text_stack[-1][1].append(ch)
            if strip_strings:
                emit_blank(ch)
            else:
                out.append(ch)
            if ch == "\n":
                line += 1
            i += 1
            continue

        # 单行注释 // ...
        if ch == "/" and i + 1 < n and source[i + 1] == "/":
            start_line = line
            start_idx = i
            i += 2
            out.append("  ")
            while i < n and source[i] != "\n":
                out.append(" ")
                i += 1
            comments.append((start_line, source[start_idx:i]))
            continue

        # 多行注释 /* ... */
        if ch == "/" and i + 1 < n and source[i + 1] == "*":
            start_line = line
            start_idx = i
            i += 2
            out.append("  ")
            while i < n:
                if source[i] == "*" and i + 1 < n and source[i + 1] == "/":
                    out.append("  ")
                    i += 2
                    break
                emit_blank(source[i])
                if source[i] == "\n":
                    line += 1
                i += 1
            comments.append((start_line, source[start_idx:i]))
            continue

        # 正则字面量 /pattern/flags
        if ch == "/" and can_start_regex:
            out.append("/")
            i += 1
            in_char_class = False
            while i < n:
                c = source[i]
                if c == "\n":
                    # 正则字面量不可跨行，遇到换行回退保护
                    out.append("\n")
                    line += 1
                    i += 1
                    break
                if c == "\\" and i + 1 < n:
                    nxt = source[i + 1]
                    if strip_strings:
                        emit_blank(c)
                        emit_blank(nxt)
                    else:
                        out.append(c)
                        out.append(nxt)
                    if nxt == "\n":
                        line += 1
                    i += 2
                    continue
                if c == "[":
                    in_char_class = True
                elif c == "]":
                    in_char_class = False
                elif c == "/" and not in_char_class:
                    out.append("/")
                    i += 1
                    while i < n and source[i].isalpha():
                        out.append(source[i])
                        i += 1
                    break
                if strip_strings:
                    emit_blank(c)
                else:
                    out.append(c)
                i += 1
            can_start_regex = False
            continue

        # 普通字符串 '...' / "..."
        if ch in ("'", '"'):
            quote = ch
            str_start_line = line
            content_start = i + 1
            out.append(quote)
            i += 1
            while i < n:
                c = source[i]
                if c == "\\" and i + 1 < n:
                    nxt = source[i + 1]
                    if strip_strings:
                        emit_blank(c)
                        emit_blank(nxt)
                    else:
                        out.append(c)
                        out.append(nxt)
                    if nxt == "\n":
                        line += 1
                    i += 2
                    continue
                if c == quote:
                    if strings_out is not None:
                        strings_out.append((str_start_line, source[content_start:i]))
                    out.append(quote)
                    i += 1
                    break
                if strip_strings:
                    emit_blank(c)
                else:
                    out.append(c)
                if c == "\n":
                    line += 1
                i += 1
            can_start_regex = False
            continue

        # 模板字符串开始 `
        if ch == "`":
            out.append("`")
            in_template_text = True
            if strings_out is not None:
                template_text_stack.append((line, []))
            i += 1
            continue

        # 空白字符
        if ch in (" ", "\t", "\r", "\n"):
            out.append(ch)
            if ch == "\n":
                line += 1
            i += 1
            continue

        # 标识符或关键字
        if _is_ident_start(ch):
            start_idx = i
            i += 1
            while i < n and _is_ident_part(source[i]):
                i += 1
            word = source[start_idx:i]
            out.append(word)
            can_start_regex = word in _REGEX_PRECEDING_KEYWORDS
            continue

        # 数字字面量
        if ch.isdigit():
            start_idx = i
            i += 1
            while i < n and (source[i].isalnum() or source[i] in (".", "_")):
                i += 1
            out.append(source[start_idx:i])
            can_start_regex = False
            continue

        # 大括号（需跟踪模板插值嵌套）
        if ch == "{":
            if template_brace_stack:
                template_brace_stack[-1] += 1
            out.append(ch)
            can_start_regex = True
            i += 1
            continue

        if ch == "}":
            out.append(ch)
            if template_brace_stack:
                if template_brace_stack[-1] == 0:
                    template_brace_stack.pop()
                    in_template_text = True
                else:
                    template_brace_stack[-1] -= 1
                    can_start_regex = True
            else:
                can_start_regex = True
            i += 1
            continue

        # ++ / -- 后不接正则
        if ch in ("+", "-") and i + 1 < n and source[i + 1] == ch:
            out.append(ch + ch)
            can_start_regex = False
            i += 2
            continue

        out.append(ch)
        can_start_regex = ch not in (")", "]")
        i += 1

    return "".join(out), comments


def strip_ts_js(source: str, *, strip_strings: bool = True) -> str:
    """剥离 TS/JS 注释（及可选普通字符串/正则内容），严格保留行号与模板插值代码。"""
    stripped, _ = _lex_ts_js(source, strip_strings=strip_strings)
    return stripped


def extract_ts_strings(source: str) -> list[tuple[int, str]]:
    """提取 TS/JS 中的普通字符串与模板字符串字面量（排除注释与正则字面量）。"""
    collected: list[tuple[int, str]] = []
    _lex_ts_js(source, strip_strings=True, strings_out=collected)
    return collected


def _norm_rel(rel_path: str) -> str:
    norm = rel_path.replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/")


def is_test_file(rel_path: str) -> bool:
    """判断路径是否属于测试文件（*.test.*, *.spec.*, __tests__/, tests/）。"""
    norm = _norm_rel(rel_path)
    parts = [p.lower() for p in PurePosixPath(norm).parts]
    if any(p in {"__tests__", "tests"} for p in parts[:-1]):
        return True
    name = parts[-1] if parts else ""
    return ".test." in name or ".spec." in name


def is_blocked_env_file(rel_path: str) -> bool:
    """判断路径是否为禁止暂存的真实 .env 文件（放行 .env.example 等模板）。"""
    name = PurePosixPath(_norm_rel(rel_path)).name.lower()
    if name in ENV_TEMPLATE_NAMES:
        return False
    return name == ".env" or name.startswith(".env.")


def check_staged_paths(paths: Sequence[str]) -> list[Violation]:
    """轨道 A：检查暂存路径中是否包含禁止提交的 .env 文件。"""
    out: list[Violation] = []
    for raw in paths:
        rel = _norm_rel(raw)
        if is_blocked_env_file(rel):
            out.append(
                Violation(
                    rel,
                    0,
                    "禁止暂存 .env",
                    "不要提交真实 .env 文件；请仅提交 .env.example / .env.sample / .env.template",
                )
            )
    return out


def _scan_secrets(rel_path: str, source: str) -> list[Violation]:
    if is_test_file(rel_path):
        return []
    out: list[Violation] = []
    for lineno, line in enumerate(source.splitlines(), 1):
        for label, pattern in SECRET_PATTERNS:
            match = pattern.search(line)
            if not match:
                continue
            if PLACEHOLDER_RE.search(match.group(0)) or PLACEHOLDER_RE.search(line):
                continue
            out.append(
                Violation(
                    rel_path,
                    lineno,
                    "密钥泄露",
                    f"疑似硬编码 {label}；请改用环境变量并在测试中使用占位符",
                )
            )
            break
    return out


TS_IGNORE_RE = re.compile(r"@ts-ignore\b")
AS_ANY_RE = re.compile(r"\bas\s+any\b")
EMPTY_CATCH_RE = re.compile(r"\bcatch\b(?:\s*\([^)]*\))?\s*\{\s*\}")
DEBUGGER_RE = re.compile(r"(?<!\.)\bdebugger\b(?!\s*:)")

_TS_IMPORT_RE = re.compile(
    r"""
    (?P<from_stmt>\b(?:import|export)\b[^;{}]*?(?:\{[^}]*\}[^;]*?)?\bfrom\s*(?P<q1>['"])(?P<m1>[^'"\n]+)(?P=q1))
    | (?P<side_effect>\bimport\s*(?P<q2>['"])(?P<m2>[^'"\n]+)(?P=q2))
    | (?P<require>(?<!\.)\brequire\s*\(\s*(?P<q3>['"])(?P<m3>[^'"\n]+)(?P=q3)\s*\))
    | (?P<dyn_import>(?<!\.)\bimport\s*\(\s*(?P<q4>['"])(?P<m4>[^'"\n]+)(?P=q4)\s*\))
    """,
    re.VERBOSE | re.DOTALL,
)

NODE_SERVER_MODULES = frozenset(
    {
        "fs",
        "child_process",
        "net",
        "tls",
        "dgram",
        "dns",
        "http",
        "https",
        "http2",
        "cluster",
        "worker_threads",
        "os",
        "v8",
        "vm",
        "inspector",
        "readline",
        "repl",
        "module",
    }
)

_FRONTEND_EXTS = frozenset({".tsx", ".jsx"})
_FRONTEND_DIRS = frozenset(
    {
        "frontend",
        "web",
        "client",
        "ui",
        "components",
        "pages",
        "views",
        "browser",
        "renderer",
        "hooks",
        "stores",
        "layouts",
    }
)
_SERVER_OR_TOOL_DIRS = frozenset(
    {"server", "backend", "api", "cli", "scripts", "node", "main"}
)


def extract_ts_imports(source: str) -> list[tuple[int, str]]:
    """基于轨道 B 词法剥离结果提取 TS/JS 导入语句（含多行 import/export/require/import()）。

    在注释与字符串均被等长替换为空格的 stripped 文本上匹配语法骨架，再按偏移从源码切片还原模块名，
    彻底避免注释或字符串内的伪导入误报。
    """
    stripped = strip_ts_js(source, strip_strings=True)
    found: list[tuple[int, str]] = []
    for match in _TS_IMPORT_RE.finditer(stripped):
        group_name = next(
            (
                name
                for name in ("m1", "m2", "m3", "m4")
                if match.group(name) is not None
            ),
            None,
        )
        if group_name is None:
            continue
        start, end = match.span(group_name)
        spec = source[start:end]
        if not spec:
            continue
        lineno = stripped.count("\n", 0, match.start()) + 1
        found.append((lineno, spec))
    return found


def is_frontend_file(rel_path: str) -> bool:
    """判断路径是否属于前端代码文件（排除服务端路由、构建脚本与配置文件）。"""
    norm = _norm_rel(rel_path)
    p = PurePosixPath(norm)
    name = p.name.lower()
    if ".config." in name or ".server." in name:
        return False
    dir_parts = {part.lower() for part in p.parts[:-1]}
    if dir_parts & _SERVER_OR_TOOL_DIRS:
        return False
    if p.suffix.lower() in _FRONTEND_EXTS:
        return True
    return bool(dir_parts & _FRONTEND_DIRS)


def _is_node_server_module(specifier: str) -> bool:
    mod = specifier.strip()
    if mod.startswith((".", "/")):
        return False
    if mod.startswith("node:"):
        mod = mod[5:]
    root_mod = mod.split("/", 1)[0]
    return root_mod in NODE_SERVER_MODULES


def _comment_body(raw_comment: str) -> str:
    text = raw_comment.strip()
    if text.startswith("//"):
        text = text[2:]
    elif text.startswith("/*"):
        text = text[2:]
        if text.endswith("*/"):
            text = text[:-2]
    lines = [ln.strip().lstrip("*").strip() for ln in text.splitlines()]
    return " ".join(ln for ln in lines if ln)


def _explained_comment_lines(comments: list[tuple[int, str]]) -> set[int]:
    """收集包含非空说明文字的注释覆盖行号（排除 @ts-ignore）。"""
    explained: set[int] = set()
    for start_line, raw in comments:
        body = _comment_body(raw)
        if not body or TS_IGNORE_RE.search(body):
            continue
        span = raw.count("\n")
        for ln in range(start_line, start_line + span + 1):
            explained.add(ln)
    return explained


def _scan_track_b(rel_path: str, source: str) -> list[Violation]:
    suffix = PurePosixPath(rel_path).suffix.lower()
    if suffix not in TS_JS_EXTS:
        return []

    stripped, comments = _lex_ts_js(source, strip_strings=True)
    test_file = is_test_file(rel_path)
    out: list[Violation] = []

    # 1. @ts-ignore（从真实注释中检出，不误报字符串）
    for start_line, raw in comments:
        for offset, cline in enumerate(raw.splitlines()):
            if TS_IGNORE_RE.search(cline):
                out.append(
                    Violation(
                        rel_path,
                        start_line + offset,
                        "禁止 @ts-ignore",
                        "请改用 @ts-expect-error 并说明原因，或修复真实类型问题",
                    )
                )

    explained_lines = _explained_comment_lines(comments)

    # 2. 无说明 as any（测试文件豁免）
    if not test_file:
        for match in AS_ANY_RE.finditer(stripped):
            lineno = stripped.count("\n", 0, match.start()) + 1
            if lineno in explained_lines or (lineno - 1) in explained_lines:
                continue
            out.append(
                Violation(
                    rel_path,
                    lineno,
                    "无说明 as any",
                    "请缩小类型或改用 unknown，确需逃逸请在同行或上一行注释写明原因",
                )
            )

    # 3. 空 catch {}（测试文件豁免）
    if not test_file:
        for match in EMPTY_CATCH_RE.finditer(stripped):
            lineno = stripped.count("\n", 0, match.start()) + 1
            out.append(
                Violation(
                    rel_path,
                    lineno,
                    "空 catch",
                    "禁止静默吞错；请记录日志、上报或显式处理异常",
                )
            )

    # 4. 残留 debugger;
    for match in DEBUGGER_RE.finditer(stripped):
        lineno = stripped.count("\n", 0, match.start()) + 1
        out.append(
            Violation(
                rel_path,
                lineno,
                "残留 debugger",
                "提交前请移除 debugger 调试断点",
            )
        )

    # 5. 前端文件越权导入 Node 服务端模块
    if is_frontend_file(rel_path):
        for lineno, spec in extract_ts_imports(source):
            if _is_node_server_module(spec):
                out.append(
                    Violation(
                        rel_path,
                        lineno,
                        "前端越权导入 Node 模块",
                        f"前端代码禁止直接导入服务端模块 {spec!r}",
                    )
                )

    return out


def check_file(rel_path: str, source: str) -> list[Violation]:
    """对单个文件执行双轨检查。"""
    norm = _norm_rel(rel_path)
    out: list[Violation] = []
    if is_blocked_env_file(norm):
        out.extend(check_staged_paths([norm]))
    out.extend(_scan_secrets(norm, source))
    out.extend(_scan_track_b(norm, source))
    return out


SKIP_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "coverage",
    "tools",
}


def _git_staged_paths(root: Path) -> list[str]:
    try:
        res = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
            cwd=str(root),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
    except OSError:
        return []
    if res.returncode != 0:
        return []
    return [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]


def scan(root: Path) -> list[Violation]:
    """扫描仓库：检查暂存区 .env 违规，并对所有 TS/JS 文件执行双轨检查。"""
    out: list[Violation] = []
    out.extend(check_staged_paths(_git_staged_paths(root)))

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() not in TS_JS_EXTS:
            continue
        rel_parts = path.relative_to(root).parts
        if SKIP_DIRS & set(rel_parts):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        out.extend(check_file(path.relative_to(root).as_posix(), text))
    return out
