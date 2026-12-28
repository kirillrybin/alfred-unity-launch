#!/usr/bin/env python3
"""Open a Unity project in the best matching installed Unity Editor."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from unity_common import (
    find_installed_editors,
    is_unity_project,
    notify,
    read_project_version,
    select_editor,
    short_error,
)

TITLE = "Unity Launch"


def build_command(project_root: Path, editor_location: Path) -> list:
    return [
        "/usr/bin/open",
        "-n",
        "-a",
        str(editor_location),
        "--args",
        "-projectPath",
        str(project_root),
    ]


def main() -> int:
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        notify(TITLE, "No project path provided.")
        return 1

    root = Path(sys.argv[1]).expanduser()
    if not is_unity_project(root):
        notify(TITLE, f"Unity project not found: {root}")
        return 1

    version = read_project_version(root)
    editor, _exact = select_editor(version, find_installed_editors())
    if editor is None:
        notify(TITLE, "Unity Editor not found. Install an editor through Unity Hub.")
        return 1

    try:
        proc = subprocess.run(
            build_command(root, editor.location),
            capture_output=True,
            text=True,
            timeout=20,
        )
    except subprocess.TimeoutExpired:
        return 0
    except OSError as exc:
        notify(TITLE, f"Could not launch Unity: {exc}")
        return 1

    if proc.returncode != 0:
        reason = short_error(proc.stderr or proc.stdout) or f"open exited with code {proc.returncode}"
        notify(TITLE, f"Could not launch Unity: {reason}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
