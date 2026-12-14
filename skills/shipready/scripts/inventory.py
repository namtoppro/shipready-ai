"""Collect local path-name hints for manual review without reading project files."""

import os
import re
from pathlib import Path


_MAX_DEPTH = 12
_MAX_ENTRIES = 20_000
_SKIP = {
    "__pycache__", "build", "cache", "coverage", "dist", "env", "node_modules",
    "out", "site-packages", "target", "vendor", "venv",
}
_MARKERS = {
    "ai": {"ai", "llm", "openai", "anthropic", "gemini", "chatgpt", "embeddings"},
    "auth": {"auth", "authentication", "authorization", "login", "signin", "session",
             "oauth", "oauth2", "jwt", "nextauth"},
    "credits": {"credit", "credits", "ledger", "wallet"},
    "database": {"db", "database", "migrations", "prisma", "alembic", "drizzle",
                 "sql", "sqlite", "sqlite3"},
    "payments": {"payment", "payments", "billing", "checkout", "stripe", "paypal"},
    "refunds": {"refund", "refunds", "chargeback", "chargebacks"},
    "tests": {"test", "tests", "spec", "specs", "e2e", "pytest", "jest", "vitest",
              "playwright", "cypress"},
}
_JS = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".mts", ".cts")
_NEXT = {"next.config.js", "next.config.mjs", "next.config.ts", "next-env.d.ts"}
_WORDS = re.compile(r"[a-z0-9]+")
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def _hints(name: str, directory: bool) -> set:
    lower = name.lower()
    words = set(_WORDS.findall(lower))
    words.update(_WORDS.findall(_CAMEL.sub(" ", name).lower()))
    hints = {hint for hint, markers in _MARKERS.items() if words & markers}
    if directory:
        return hints
    if lower in _NEXT:
        hints.add("nextjs")
    if lower.endswith(_JS) or lower in {"package.json", "tsconfig.json", "yarn.lock"}:
        hints.add("javascript")
    if lower.endswith((".py", ".pyi")) or lower in {
        "pyproject.toml", "requirements.txt", "pipfile", "poetry.lock", "uv.lock",
    }:
        hints.add("python")
    return hints


def _open_root(root: Path, flags: int) -> int:
    # O_NOFOLLOW only guards the last component of each open.
    fd = os.open(root.anchor or ".", flags)
    components = root.parts[1:] if root.anchor else root.parts
    for part in components:
        try:
            child = os.open(part, flags, dir_fd=fd)
        finally:
            os.close(fd)
        fd = child
    return fd


def scan(root: Path) -> dict:
    """Return positive hints only. A limited walk may have missed more hints.

    Reject inaccessible or symlinked roots without echoing the supplied path.
    """
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise ValueError("Path inventory requires POSIX directory support.")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    hints = set()
    remaining = _MAX_ENTRIES
    limited = False

    def visit(fd: int, depth: int) -> None:
        nonlocal remaining, limited
        with os.scandir(fd) as entries:
            for entry in entries:
                if not remaining:
                    limited = True
                    return
                remaining -= 1
                name = entry.name
                if name.startswith(".") or name.lower() in _SKIP:
                    continue
                try:
                    directory = entry.is_dir(follow_symlinks=False)
                    if not directory and not entry.is_file(follow_symlinks=False):
                        continue
                    hints.update(_hints(name, directory))
                    if not directory:
                        continue
                    if depth >= _MAX_DEPTH:
                        limited = True
                        continue
                    child = os.open(name, flags, dir_fd=fd)
                    try:
                        visit(child, depth + 1)
                    finally:
                        os.close(child)
                except OSError:
                    limited = True

    try:
        fd = _open_root(root, flags)
        try:
            visit(fd, 0)
        finally:
            os.close(fd)
    except (OSError, ValueError):
        raise ValueError("Use a readable project directory without symlinks.") from None
    return {"source": "path_names_only", "hints": sorted(hints), "limited": limited}
