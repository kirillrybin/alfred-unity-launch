#!/usr/bin/env python3
"""Open a Unity project in JetBrains Rider."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from typing import Optional

from unity_common import HOME, notify, short_error

TITLE = "Unity Launch"
TOOLBOX_SCRIPT = HOME / "Library" / "Application Support" / "JetBrains" / "Toolbox" / "scripts" / "rider"
TOOLBOX_APP_RE = re.compile(r'"(/[^"]+?\.app)(?:/|"|$)')


def _is_app(path: Path) -> bool:
    try:
        return path.is_dir() and (path / "Contents" / "Info.plist").is_file()
    except OSError:
        return False


def find_rider_app() -> Optional[Path]:
    candidates = [
        Path("/Applications/Rider.app"),
        HOME / "Applications" / "Rider.app",
    ]

    try:
        script_text = TOOLBOX_SCRIPT.read_text(encoding="utf-8", errors="replace")
    except OSError:
        script_text = ""
    for match in TOOLBOX_APP_RE.findall(script_text):
        candidates.append(Path(match))

    for candidate in candidates:
        if _is_app(candidate):
            return Path.resolve(candidate)

    try:
        proc = subprocess.run(
            [
                "/usr/bin/mdfind",
                "kMDItemFSName == 'Rider.app' && kMDItemContentType == 'com.apple.application-bundle'",
            ],
            capture_output=True,
            text=True,
            timeout=2.5,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode == 0:
        for line in proc.stdout.splitlines():
            candidate = Path(line.strip())
            if _is_app(candidate):
                return Path.resolve(candidate)
    return None


def build_command(project_root: Path, rider_app: Path) -> list:
    return [
        "/usr/bin/open",
        "-n",
        "-a",
        str(rider_app),
        "--args",
        str(project_root),
    ]


def main() -> int:
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        notify(TITLE, "No project path provided.")
        return 1

    root = Path(sys.argv[1]).expanduser()
    if not root.is_dir():
        notify(TITLE, f"Project folder not found: {root}")
        return 1

    rider_app = find_rider_app()
    if rider_app is None:
        notify(TITLE, "Rider not found. Install Rider or place Rider.app in /Applications.")
        return 1

    try:
        proc = subprocess.run(
            build_command(root, rider_app),
            capture_output=True,
            text=True,
            timeout=20,
        )
    except subprocess.TimeoutExpired:
        return 0
    except OSError as exc:
        notify(TITLE, f"Could not open Rider: {exc}")
        return 1

    if proc.returncode != 0:
        reason = short_error(proc.stderr or proc.stdout) or f"open exited with code {proc.returncode}"
        notify(TITLE, f"Could not open Rider: {reason}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
