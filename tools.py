"""Checked file tools. Only relative text paths inside workspace/ are accepted."""
import difflib
import os
import subprocess
import sys
from pathlib import Path
from config import MAX_FILE_BYTES, MAX_TOOL_OUTPUT, MAX_WRITE_BYTES, WORKSPACE

ALLOWED_SUFFIXES = {".py", ".md", ".txt"}
HIDDEN_NAMES = {"__pycache__", ".git", ".venv", ".env"}


class ToolError(Exception):
    """Invalid or blocked tool request."""


def safe_path(name: str, *, allowed_suffixes=ALLOWED_SUFFIXES) -> Path:
    if not isinstance(name, str) or not name.strip() or "\x00" in name:
        raise ToolError("A filename is required.")
    if "\\" in name or name.startswith("/") or ":" in name:
        raise ToolError("Only relative workspace paths are allowed.")
    relative = Path(name)
    if relative.is_absolute() or any(p in ("", ".", "..") for p in relative.parts):
        raise ToolError("Path may not go outside workspace.")
    if any(p.startswith(".") or p in HIDDEN_NAMES for p in relative.parts):
        raise ToolError("Hidden or internal paths are blocked.")
    if relative.suffix.lower() not in allowed_suffixes:
        raise ToolError("Allowed types: " + ", ".join(sorted(allowed_suffixes)))
    root = WORKSPACE.resolve()
    cursor = root
    for part in relative.parts:
        cursor = cursor / part
        if cursor.is_symlink():
            raise ToolError("Symbolic links are blocked.")
    target = (root / relative).resolve()
    if not target.is_relative_to(root) or target == root:
        raise ToolError("Path is outside workspace.")
    return target


def list_files() -> str:
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    found = []
    for item in sorted(WORKSPACE.rglob("*")):
        if not item.is_file() or item.is_symlink():
            continue
        try:
            safe_path(item.relative_to(WORKSPACE).as_posix())
        except ToolError:
            continue
        found.append(item.relative_to(WORKSPACE).as_posix())
        if len(found) >= 80:
            break
    return "\n".join(found) if found else "Workspace is empty."


def read_file(path: str) -> str:
    target = safe_path(path)
    if not target.is_file():
        raise ToolError(f"File not found: {path}")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise ToolError(f"File exceeds {MAX_FILE_BYTES} bytes.")
    try:
        return target.read_text(encoding="utf-8")
    except (UnicodeError, OSError) as error:
        raise ToolError(f"Could not read file: {error}") from error


def preview_write(path: str, content: str) -> str:
    target = safe_path(path)
    if not isinstance(content, str):
        raise ToolError("Content must be text.")
    if len(content.encode("utf-8")) > MAX_WRITE_BYTES:
        raise ToolError("Proposed file is too large.")
    if target.exists() and not target.is_file():
        raise ToolError("Cannot replace a directory.")
    old = read_file(path) if target.is_file() else ""
    diff = list(difflib.unified_diff(
        old.splitlines(keepends=True), content.splitlines(keepends=True),
        fromfile=f"before/{path}", tofile=f"after/{path}",
    ))
    return "".join(diff[:80]) + ("\n...more changes not displayed...\n" if len(diff) > 80 else "") or "No changes."


def write_file(path: str, content: str) -> str:
    """Caller MUST ask user for approval before invoking this function."""
    target = safe_path(path)
    if not isinstance(content, str) or len(content.encode("utf-8")) > MAX_WRITE_BYTES:
        raise ToolError("Invalid or oversized file contents.")
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.write_text(content, encoding="utf-8")
    except OSError as error:
        raise ToolError(f"Could not write file: {error}") from error
    return f"Saved {path} ({len(content.encode('utf-8'))} bytes)."


def run_python(path: str) -> str:
    """Execute an approved Python script on the host. NOT A SECURITY SANDBOX."""
    target = safe_path(path, allowed_suffixes={".py"})
    if not target.is_file():
        raise ToolError(f"Python file not found: {path}")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise ToolError("Python file is too large.")
    environment = {
        key: os.environ[key] for key in
        ("PATH", "SystemRoot", "WINDIR", "TEMP", "TMP", "TMPDIR")
        if key in os.environ
    }
    try:
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(target)],
            cwd=WORKSPACE, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
            timeout=10, env=environment, check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise ToolError("Script stopped after 10 seconds.") from error
    except OSError as error:
        raise ToolError(f"Could not run Python: {error}") from error
    output = (result.stdout + result.stderr).strip() or "(No output)"
    return f"Exit code: {result.returncode}\n{output[:MAX_TOOL_OUTPUT]}"
