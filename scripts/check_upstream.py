#!/usr/bin/env python3
"""Read-only upstream tracker inspector for eng-flow.

Validates upstream-manifest.json structure in --offline mode, and in online
mode queries remote HEAD commits via `git ls-remote` without modifying or
overwriting any local source files.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = REPO_ROOT / "upstream-manifest.json"
HEX_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
ABS_PATH_RE = re.compile(r"^(?:[A-Za-z]:[\\/]|/|file://)")


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(encoding="utf-8", errors="replace")


def validate_manifest(
    manifest_path: Path, repo_root: Path | None = None
) -> tuple[dict[str, Any] | None, list[str]]:
    """Validate upstream manifest structure, URLs, and relative local mappings."""
    root = (repo_root or manifest_path.parent).resolve()
    errors: list[str] = []

    if not manifest_path.is_file():
        return None, [f"Manifest not found: {manifest_path}"]

    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return None, [f"Invalid JSON in manifest: {exc}"]

    if not isinstance(data, dict):
        return None, ["Manifest root must be a JSON object."]

    if not isinstance(data.get("schema_version"), str) or not data["schema_version"]:
        errors.append("Missing or empty 'schema_version'.")

    upstreams = data.get("upstreams")
    if not isinstance(upstreams, list) or not upstreams:
        errors.append("'upstreams' must be a non-empty list.")
        return None, errors

    seen_ids: set[str] = set()
    for idx, entry in enumerate(upstreams, 1):
        prefix = f"upstreams[{idx}]"
        if not isinstance(entry, dict):
            errors.append(f"{prefix} must be an object.")
            continue

        uid = entry.get("id")
        if not isinstance(uid, str) or not uid.strip():
            errors.append(f"{prefix}.id must be a non-empty string.")
        elif uid in seen_ids:
            errors.append(f"Duplicate upstream id: '{uid}'.")
        else:
            seen_ids.add(uid)

        repo_url = entry.get("repo_url")
        if not isinstance(repo_url, str) or not repo_url.startswith("https://"):
            errors.append(f"{prefix}.repo_url must be an https:// URL.")
        elif ABS_PATH_RE.match(repo_url):
            errors.append(f"{prefix}.repo_url must not be a local path.")

        branch = entry.get("default_branch")
        if not isinstance(branch, str) or not branch.strip():
            errors.append(f"{prefix}.default_branch must be a non-empty string.")

        sync_note = entry.get("sync_note")
        if not isinstance(sync_note, str) or not sync_note.strip():
            errors.append(f"{prefix}.sync_note must be a non-empty string.")
        elif ABS_PATH_RE.search(sync_note):
            errors.append(f"{prefix}.sync_note must not contain local absolute paths.")

        synced_commit = entry.get("synced_commit")
        if synced_commit is not None and (
            not isinstance(synced_commit, str) or not HEX_SHA_RE.match(synced_commit)
        ):
            errors.append(
                f"{prefix}.synced_commit must be null or a 7-40 char hex SHA."
            )

        mappings = entry.get("local_mappings")
        if (
            not isinstance(mappings, list)
            or not mappings
            or not all(isinstance(m, str) and m.strip() for m in mappings)
        ):
            errors.append(
                f"{prefix}.local_mappings must be a non-empty list of relative paths."
            )
        else:
            for rel in mappings:
                if ABS_PATH_RE.match(rel) or Path(rel).is_absolute():
                    errors.append(
                        f"{prefix}.local_mappings contains forbidden absolute path: '{rel}'."
                    )
                    continue
                if ".." in Path(rel).parts:
                    errors.append(
                        f"{prefix}.local_mappings contains parent traversal: '{rel}'."
                    )
                    continue
                target = (root / rel).resolve()
                if not target.exists():
                    errors.append(
                        f"{prefix}.local_mappings target does not exist: '{rel}'."
                    )

    return (data if not errors else None), errors


def query_remote_head(
    repo_url: str, branch: str, timeout_sec: int = 15
) -> tuple[str | None, str | None]:
    """Read-only query of a remote branch HEAD SHA via `git ls-remote`."""
    ref = f"refs/heads/{branch}"
    try:
        proc = subprocess.run(
            ["git", "ls-remote", repo_url, ref],
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)

    if proc.returncode != 0:
        detail = proc.stderr.strip() or proc.stdout.strip() or f"exit {proc.returncode}"
        return None, detail

    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[1] == ref and HEX_SHA_RE.match(parts[0]):
            return parts[0], None
    return None, f"Branch ref '{ref}' not found on remote."


def check_upstreams(
    manifest_path: Path,
    *,
    offline: bool = False,
    repo_root: Path | None = None,
    timeout_sec: int = 15,
) -> dict[str, Any]:
    """Validate manifest and optionally perform read-only remote HEAD checks."""
    data, errors = validate_manifest(manifest_path, repo_root=repo_root)
    if errors or data is None:
        return {
            "status": "INVALID",
            "mode": "offline" if offline else "online",
            "errors": errors,
            "upstreams": [],
        }

    results: list[dict[str, Any]] = []
    any_query_failed = False
    for entry in data["upstreams"]:
        item: dict[str, Any] = {
            "id": entry["id"],
            "repo_url": entry["repo_url"],
            "default_branch": entry["default_branch"],
            "synced_commit": entry.get("synced_commit"),
            "local_mappings": entry["local_mappings"],
            "sync_note": entry["sync_note"],
        }
        if offline:
            item["status"] = "VALID_OFFLINE"
        else:
            remote_sha, err = query_remote_head(
                entry["repo_url"], entry["default_branch"], timeout_sec=timeout_sec
            )
            item["remote_head"] = remote_sha
            if err:
                any_query_failed = True
                item["status"] = "QUERY_FAILED"
                item["error"] = err
            elif entry.get("synced_commit") is None:
                item["status"] = "UNPINNED"
            elif remote_sha and remote_sha.startswith(entry["synced_commit"]):
                item["status"] = "UP_TO_DATE"
            else:
                item["status"] = "UPDATE_AVAILABLE"
        results.append(item)

    overall = "OK" if not any_query_failed else "PARTIAL_ERROR"
    return {
        "status": overall,
        "mode": "offline" if offline else "online",
        "errors": [],
        "upstreams": results,
    }


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(
        description="Read-only upstream manifest validator and remote commit inspector."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST,
        help="Path to upstream-manifest.json",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="Validate manifest structure and local mappings without network calls.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print structured JSON output.",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=15,
        help="Timeout in seconds for each read-only git ls-remote query.",
    )
    args = parser.parse_args(argv)

    report = check_upstreams(
        args.manifest,
        offline=args.offline,
        timeout_sec=args.timeout,
    )
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        if report["errors"]:
            for err in report["errors"]:
                print(f"[ERROR] {err}", file=sys.stderr)
        else:
            for item in report["upstreams"]:
                remote = item.get("remote_head") or "-"
                print(
                    f"[{item['status']}] {item['id']} ({item['default_branch']}) "
                    f"synced={item['synced_commit'] or 'unpinned'} remote={remote}"
                )

    return 0 if report["status"] == "OK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
