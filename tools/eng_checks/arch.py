"""架构边界检查：机制通用，规则声明式。

规则不再硬编码在代码里，而是 `layer_rules.toml` 的几行声明——换项目只改配置，
执行器不动。这也是它适合从本项目抽成通用工具的原因。

为什么要它：规则写在文档里没人执行，「api 层直接写库」这类腐化是慢慢发生的，
等发现时已经散落各处。AST 检查能在提交那一刻拦住。
"""

from __future__ import annotations

import ast
import posixpath
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

TS_JS_EXTS = frozenset({".ts", ".tsx", ".js", ".jsx", ".mts", ".cts", ".mjs", ".cjs"})

# 只认真正的写库语句形态，避免把错误提示里提到 DELETE 误判
WRITE_SQL_RE = re.compile(
    r"\b(insert\s+into|update\s+[a-z_]+\s+set|delete\s+from|create\s+table|drop\s+table)\b",
    re.IGNORECASE,
)

RULES_FILE = "layer_rules.toml"

# 配置文件缺失时的通用安全兜底（不强绑定特定项目目录）
DEFAULT_RULES: dict[str, object] = {
    "dirs": ["."],
    "write_sql_allowed_prefixes": [],
    "import_deny": [],
    "driver_deny": [],
}


@dataclass(frozen=True)
class Violation:
    path: str
    line: int
    rule: str
    detail: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line} [{self.rule}] {self.detail}"


class RuleConfigError(RuntimeError):
    """规则文件存在但不可用。

    不能静默退回默认口径：那样规则没生效却照样显示「通过」，比没有检查更危险。
    """


def _require_str_list(data: dict[str, object], key: str, where: str) -> None:
    value = data.get(key)
    if value is None:
        return
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise RuleConfigError(f"{where}: {key} 必须是字符串数组")


def load_rules(path: Path) -> dict[str, object]:
    """读声明式规则。

    - 文件不存在 → 用默认口径（项目可以不配）
    - 文件存在但读不出/写错 → **报错**，不退回默认
    """
    if not path.is_file():
        return DEFAULT_RULES
    try:
        with path.open("rb") as fh:
            data = tomllib.load(fh)
    except (OSError, tomllib.TOMLDecodeError) as exc:
        raise RuleConfigError(f"{path.name} 读不出来：{exc}") from exc

    where = path.name
    _require_str_list(data, "dirs", where)
    _require_str_list(data, "write_sql_allowed_prefixes", where)
    deny = data.get("import_deny", [])
    if not isinstance(deny, list):
        raise RuleConfigError(f"{where}: import_deny 必须是数组")
    for idx, rule in enumerate(deny, 1):
        if not isinstance(rule, dict):
            raise RuleConfigError(f"{where}: import_deny 第 {idx} 项必须是表")
        if not isinstance(rule.get("path_prefix"), str):
            raise RuleConfigError(f"{where}: import_deny 第 {idx} 项缺 path_prefix")
        modules = rule.get("modules")
        if (
            not isinstance(modules, list)
            or not modules
            or not all(isinstance(m, str) for m in modules)
        ):
            raise RuleConfigError(
                f"{where}: import_deny 第 {idx} 项的 modules 必须是非空字符串数组"
            )

    merged = dict(DEFAULT_RULES)
    merged.update({k: v for k, v in data.items() if v})
    return merged


def _imports(tree: ast.AST) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(node.lineno, a.name) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.append((node.lineno, node.module))
    return found


def _strings(tree: ast.AST) -> list[tuple[int, str]]:
    return [
        (n.lineno, n.value)
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, str)
    ]


def _matches(rel_path: str, prefixes: object) -> bool:
    return isinstance(prefixes, list) and any(
        rel_path.startswith(str(p)) for p in prefixes
    )


def _strip_ts_ext(path_str: str) -> str:
    lower = path_str.lower()
    for ext in TS_JS_EXTS:
        if lower.endswith(ext):
            path_str = path_str[: -len(ext)]
            break
    if path_str.endswith("/index"):
        path_str = path_str[:-6]
    return path_str


def _resolve_ts_module(rel_path: str, spec: str) -> str:
    """将 TS/JS 相对导入归一为相对仓库根的 POSIX 路径；非相对导入保持原样。"""
    cleaned = spec.strip()
    if cleaned.startswith("."):
        base_dir = PurePosixPath(rel_path.replace("\\", "/")).parent.as_posix()
        joined = cleaned if base_dir in ("", ".") else f"{base_dir}/{cleaned}"
        norm = posixpath.normpath(joined)
        while norm.startswith("./"):
            norm = norm[2:]
        return _strip_ts_ext(norm)
    return cleaned


def _module_matches(module: str, rule_target: str) -> bool:
    """跨语言模块匹配：支持点分前缀（src.store）与路径前缀（src/store、@app/store）。"""
    mod = module.strip()
    target = rule_target.strip().lstrip("./").rstrip("/")
    if not mod or not target:
        return False

    candidates = [mod]
    if mod.startswith("node:"):
        candidates.append(mod[5:])

    target_slash = (
        target.replace(".", "/")
        if "/" not in target and not target.startswith("@")
        else target
    )
    target_dot = target.replace("/", ".")

    for cand in candidates:
        cand_clean = cand.lstrip("./").rstrip("/")
        if (
            cand_clean == target
            or cand_clean.startswith(target + ".")
            or cand_clean.startswith(target + "/")
        ):
            return True
        if "/" in cand_clean:
            cand_no_ext = _strip_ts_ext(cand_clean)
            if cand_no_ext == target_slash or cand_no_ext.startswith(
                target_slash + "/"
            ):
                return True
            cand_dot = cand_no_ext.replace("/", ".")
            if cand_dot == target_dot or cand_dot.startswith(target_dot + "."):
                return True
        elif "." in cand_clean:
            if cand_clean == target_dot or cand_clean.startswith(target_dot + "."):
                return True
    return False


def _extract_imports_and_strings(
    rel_path: str, source: str
) -> tuple[list[tuple[int, str]], list[tuple[int, str]], list[Violation]]:
    suffix = PurePosixPath(rel_path.replace("\\", "/")).suffix.lower()
    if suffix in TS_JS_EXTS:
        from . import ts_guard

        raw_imports = ts_guard.extract_ts_imports(source)
        imports = [(ln, _resolve_ts_module(rel_path, spec)) for ln, spec in raw_imports]
        strings = ts_guard.extract_ts_strings(source)
        return imports, strings, []

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return (
            [],
            [],
            [Violation(rel_path, exc.lineno or 0, "语法", f"无法解析：{exc.msg}")],
        )
    return _imports(tree), _strings(tree), []


def check_file(
    rel_path: str, source: str, rules: dict[str, object] | None = None
) -> list[Violation]:
    """检查单个文件（支持 Python 与 TS/JS）。rel_path 用 / 分隔、相对仓库根。"""
    active = rules or DEFAULT_RULES
    norm_rel = rel_path.replace("\\", "/")
    imports, strings, parse_errors = _extract_imports_and_strings(norm_rel, source)
    if parse_errors:
        return parse_errors

    out: list[Violation] = []

    allowed = active.get("write_sql_allowed_prefixes", [])
    if isinstance(allowed, list) and allowed and not _matches(norm_rel, allowed):
        for lineno, text in strings:
            if WRITE_SQL_RE.search(text):
                out.append(
                    Violation(
                        norm_rel,
                        lineno,
                        "禁止越层写库",
                        f"出现写库 SQL；只允许在 {', '.join(str(p) for p in allowed)} 中写库",
                    )
                )

    deny = active.get("import_deny", [])
    if isinstance(deny, list):
        for rule in deny:
            if not isinstance(rule, dict):
                continue
            prefix = str(rule.get("path_prefix", ""))
            if not prefix or not norm_rel.startswith(prefix):
                continue
            layer = str(rule.get("layer", "该层"))
            modules = [str(m) for m in rule.get("modules", [])]
            for lineno, module in imports:
                if any(_module_matches(module, m) for m in modules):
                    out.append(
                        Violation(
                            norm_rel,
                            lineno,
                            f"{layer}依赖违规",
                            f"import 了 {module}；违反 layer_rules.toml 分层边界约束",
                        )
                    )
    drivers = active.get("driver_deny", [])
    if isinstance(drivers, list):
        for rule in drivers:
            if not isinstance(rule, dict):
                continue
            if _matches(norm_rel, rule.get("allowed_prefixes")):
                continue
            modules = [str(m) for m in rule.get("modules", [])]
            for lineno, module in imports:
                if any(_module_matches(module, m) for m in modules):
                    out.append(
                        Violation(
                            norm_rel,
                            lineno,
                            "不得直连数据库驱动",
                            f"import 了 {module}；数据库访问只能经允许的数据层",
                        )
                    )
    return out


SKIP_DIRS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
    "dist",
    "build",
    ".next",
}
SOURCE_EXTS = frozenset({".py"}) | TS_JS_EXTS


def scan(root: Path, rules: dict[str, object] | None = None) -> list[Violation]:
    """按配置扫指定目录（同时覆盖 Python 与 TS/JS 源文件）。目录不存在时跳过。"""
    if rules is None:
        try:
            active = load_rules(root / RULES_FILE)
        except RuleConfigError as exc:
            # 把配置错误当成一条违规报出去，退出码非 0——不许静默降级
            return [Violation(RULES_FILE, 0, "规则文件", str(exc))]
    else:
        active = rules
    dirs = active.get("dirs", ["."])
    dirs = [str(d) for d in dirs] if isinstance(dirs, list) else ["."]

    out: list[Violation] = []
    scanned = 0
    for name in dirs:
        base = root / name
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in SOURCE_EXTS:
                continue
            if SKIP_DIRS & set(path.relative_to(root).parts):
                continue
            rel = path.relative_to(root).as_posix()
            scanned += 1
            out.extend(
                check_file(
                    rel, path.read_text(encoding="utf-8", errors="replace"), active
                )
            )

    if scanned == 0 and dirs != ["."]:
        # 显式指定了子目录却一个源文件都没扫到，说明配置目录名大概率写错了。
        out.append(
            Violation(
                RULES_FILE,
                0,
                "规则空转",
                f"按 dirs={dirs} 没扫到任何 Python 或 TS/JS 源文件；请确认规则里的目录名对不对",
            )
        )
    return out
