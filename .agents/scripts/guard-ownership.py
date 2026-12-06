#!/usr/bin/env python3
"""Antigravity PreToolUse hook enforcing ownership boundaries for user-owned code & docs."""

import json
import os
import re
import sys
from pathlib import Path

PROTECTED_PREFIXES = (
    "policy-engine/src/main",
    "product-catalog/src/main",
    "event-relay/src/main",
    "docs",
)

FILE_WRITE_TOOL_KEYWORDS = ("write", "edit", "replace", "patch", "delete")
COMMAND_TOOL_KEYWORDS = ("run_command", "bash", "shell", "exec", "terminal")
PATH_ARG_KEYS = (
    "Path",
    "path",
    "TargetFile",
    "targetFile",
    "file_path",
    "target_path",
    "TargetPath",
    "DestinationFile",
    "destination",
)

CMD_WRITE_PATTERNS = (
    re.compile(r"(?<![-=])>>?(?![=>&])"),
    re.compile(r"(?:^|[;|&(\s])tee\b"),
    re.compile(r"\bsed\s+(?:-[^\s]*i|--in-place)"),
    re.compile(r"\bperl\s+-[^\s]*i"),
    re.compile(r"(?:^|[;|&(\s])mv\s"),
    re.compile(r"(?:^|[;|&(\s])cp\s"),
    re.compile(r"(?:^|[;|&(\s])rm\s"),
    re.compile(r"\bcat\s*<<"),
    re.compile(r"(?:^|[;|&(\s])install\s"),
    re.compile(r"(?:^|[;|&(\s])dd\s"),
    re.compile(r"(?:^|[;|&(\s])truncate\s"),
)

CMD_PROTECTED_PATH_PATTERN = re.compile(
    r"(?:^|[\s\"'=:/(])("
    r"policy-engine/src/main(?:/|\b)|"
    r"product-catalog/src/main(?:/|\b)|"
    r"event-relay/src/main(?:/|\b)|"
    r"db/migration(?:/|\b)|"
    r"docs(?:/|\b)"
    r")"
)

BENIGN_REDIR_PATTERN = re.compile(r"(?:[012&]?>&\s*[12]|[012&]?>\s*/dev/null)")


def allow() -> None:
    print(json.dumps({"decision": "allow"}))
    sys.exit(0)


def deny(reason: str) -> None:
    print(json.dumps({"decision": "deny", "reason": reason}, ensure_ascii=False))
    sys.exit(0)


def normalize_rel_path(raw_path: str, repo_root: Path, cwd: str) -> str:
    cleaned = raw_path.strip().replace("\\", "/")
    if not cleaned:
        return ""

    base_dir = Path(cwd) if cwd else repo_root
    if not base_dir.is_absolute():
        base_dir = repo_root / base_dir

    candidate = Path(cleaned)
    full_path = Path(os.path.normpath(str(candidate if candidate.is_absolute() else base_dir / candidate)))

    for root in (Path(os.path.normpath(str(repo_root))), Path(os.path.normpath(str(base_dir)))):
        try:
            rel = full_path.relative_to(root).as_posix()
            return "" if rel == "." else rel
        except ValueError:
            continue

    return full_path.as_posix()


def is_protected_path(rel_path: str) -> bool:
    if not rel_path:
        return False
    norm = rel_path.strip("/")
    for prefix in PROTECTED_PREFIXES:
        if norm == prefix or norm.startswith(f"{prefix}/"):
            return True
    if norm == "db/migration" or norm.startswith("db/migration/") or "/db/migration/" in f"/{norm}/":
        return True
    return False


def extract_paths(args: dict) -> list[str]:
    paths: list[str] = []
    for key in PATH_ARG_KEYS:
        val = args.get(key)
        if isinstance(val, str) and val.strip():
            paths.append(val)
    extra = args.get("paths")
    if isinstance(extra, list):
        paths.extend(str(item) for item in extra if isinstance(item, str) and item.strip())
    return paths


def main() -> None:
    try:
        raw_input = sys.stdin.read()
        if not raw_input.strip():
            allow()
        payload = json.loads(raw_input)
        if not isinstance(payload, dict):
            allow()
    except Exception:
        allow()

    tool_call = payload.get("toolCall")
    if not isinstance(tool_call, dict):
        allow()

    tool_name = str(tool_call.get("name") or "").lower()
    args = tool_call.get("args")
    if not isinstance(args, dict):
        args = {}
    cwd = str(payload.get("cwd") or "")
    repo_root = Path(__file__).resolve().parents[2]

    if any(kw in tool_name for kw in FILE_WRITE_TOOL_KEYWORDS):
        for raw_path in extract_paths(args):
            rel = normalize_rel_path(raw_path, repo_root, cwd)
            if is_protected_path(rel):
                deny(
                    f"소유권 보호 경로({rel})는 사용자 직접 작성 영역입니다. "
                    "AI가 직접 수정하지 말고 힌트·패치 제안만 제공하세요."
                )
        allow()

    if any(kw in tool_name for kw in COMMAND_TOOL_KEYWORDS):
        cmd = str(args.get("CommandLine") or args.get("command") or args.get("cmd") or "")
        if cmd:
            cmd_sanitized = BENIGN_REDIR_PATTERN.sub(" ", cmd)
            has_write = any(pat.search(cmd_sanitized) for pat in CMD_WRITE_PATTERNS)
            match = CMD_PROTECTED_PATH_PATTERN.search(cmd)
            if has_write and match:
                deny(
                    f"셸 명령으로 소유권 보호 경로({match.group(1)}) 수정 시도가 감지되어 차단했습니다. "
                    "패치 제안 또는 사용자 안내로 전환하세요."
                )
        allow()

    allow()


if __name__ == "__main__":
    main()
