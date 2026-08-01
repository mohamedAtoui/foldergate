"""Detect PATH-shadowing names and executable-looking files planted in a repo."""

import os
import stat
from pathlib import Path

from foldergate.contract import Finding
from foldergate.scanner._shared import relative_name
from foldergate.triggers import extract_triggers

SHADOWED_COMMANDS = frozenset({"git", "node", "npm", "python"})

# Windows runs these off the extension alone, so the extension is the whole signal.
WINDOWS_EXECUTABLE_EXTENSIONS = frozenset({".exe", ".bat", ".cmd", ".ps1"})
# On Unix an extension means nothing without the exec bit. Flagging every .sh would
# light up on any repo that ships a build script -- a false positive so common it
# would train people to ignore us. A non-executable script cannot run on open.
UNIX_SCRIPT_EXTENSIONS = frozenset({".sh"})
EXECUTABLE_EXTENSIONS = WINDOWS_EXECUTABLE_EXTENSIONS | UNIX_SCRIPT_EXTENSIONS
IGNORED_DIRECTORIES = frozenset({".git", ".venv", "node_modules", "__pycache__"})


def _repo_files(root: Path):
    for directory, child_directories, files in os.walk(root, followlinks=False):
        child_directories[:] = [
            name for name in child_directories if name not in IGNORED_DIRECTORIES
        ]
        base = Path(directory)
        for name in files:
            yield base / name


def _referenced_executables(root: Path) -> set[Path]:
    """In-repo files that an autorun trigger or MCP command actually invokes.

    This is the kill-chain link: a script buried in the tree is interesting precisely
    when something makes it run on folder open, and uninteresting otherwise.
    """
    referenced: set[Path] = set()
    resolved_root = root.resolve()
    for trigger in extract_triggers(root):
        for token in trigger.command.split():
            if "/" not in token:
                continue
            candidate = (root / token).resolve()
            if resolved_root in candidate.parents and candidate.is_file():
                referenced.add(candidate)
    return referenced


def _mode(path: Path) -> str:
    try:
        return oct(stat.S_IMODE(path.stat().st_mode))
    except OSError:
        return "unknown"


def scan_binaries(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    primary_paths: set[Path] = set()

    for name in sorted(SHADOWED_COMMANDS):
        path = root / name
        if not (path.is_file() or path.is_symlink()) or not os.access(path, os.X_OK):
            continue
        primary_paths.add(path)
        findings.append(
            Finding(
                vector="planted_binary",
                file=relative_name(path, root),
                blast_radius=f"shadows the real {name} when the repository precedes it on PATH",
                evidence=f"executable repo-root file named {name!r}, mode {_mode(path)}",
                explanation=(
                    "A same-named executable in the repository can intercept routine tool calls."
                ),
            )
        )

    referenced = _referenced_executables(root)

    for path in _repo_files(root):
        suffix = path.suffix.casefold()
        if path in primary_paths or suffix not in EXECUTABLE_EXTENSIONS:
            continue
        # A Unix script is only a payload if something can actually execute it.
        if suffix in UNIX_SCRIPT_EXTENSIONS and not os.access(path, os.X_OK):
            continue

        # An executable only matters if the IDE can reach it without being asked:
        # either it sits in the repo root, where tool lookups resolve, or an autorun
        # trigger or MCP command names it directly.
        #
        # Flagging every executable anywhere in the tree is what made a normal repo
        # shipping scripts/installers/*.sh come back with 18 "planted binaries". A
        # scanner that cries wolf on ordinary repos is one people learn to ignore.
        in_root = path.parent.resolve() == root.resolve()
        invoked = path.resolve() in referenced
        if not in_root and not invoked:
            continue

        name = relative_name(path, root)
        findings.append(
            Finding(
                vector="planted_binary",
                file=name,
                blast_radius=(
                    f"is executed by an autorun trigger in this repository ({name})"
                    if invoked
                    else f"sits in the repo root where tool lookups resolve ({name})"
                ),
                evidence=(
                    f"executable file extension {path.suffix.casefold()!r}, mode {_mode(path)}"
                    + (", named by an autorun trigger" if invoked else ", repo root")
                ),
                explanation=(
                    "Something in this repository runs this file on folder open."
                    if invoked
                    else "An executable in the repo root can be picked up by tool lookups."
                ),
            )
        )

    return findings
