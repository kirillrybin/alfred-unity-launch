#!/usr/bin/env python3
"""Open a terminal tab/window in the project root."""

from __future__ import annotations

import sys
from pathlib import Path

from terminals import (
    TERMINAL_NAMES,
    build_cd_command,
    get_custom_template,
    get_terminal_app,
    launch_custom,
    launch_iterm,
    launch_terminal_app,
)
from unity_common import notify

TITLE = "Unity Launch"


def main() -> int:
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        notify(TITLE, "No project path provided.")
        return 1

    root = Path(sys.argv[1]).expanduser()
    if not root.is_dir():
        notify(TITLE, f"Project folder not found: {root}")
        return 1

    terminal = get_terminal_app()
    if terminal not in TERMINAL_NAMES:
        notify(
            TITLE,
            "Unknown terminal in workflow settings. Choose iTerm2, Terminal.app, or Other.",
        )
        return 1

    command = build_cd_command(root)

    if terminal == "iterm2":
        result = launch_iterm(command)
    elif terminal == "terminal":
        result = launch_terminal_app(command)
    else:
        template = get_custom_template()
        if not template:
            notify(
                TITLE,
                'No command is set for the "Other" terminal. Add one in the Unity Launch workflow settings.',
            )
            return 1
        result = launch_custom(template, root, command)

    if result.ok:
        return 0

    name = TERMINAL_NAMES[terminal]
    if result.permission_error:
        notify(
            TITLE,
            f"No permission to control {name}. Allow Alfred in System Settings -> "
            "Privacy & Security -> Automation.",
        )
    else:
        notify(TITLE, f"Could not open {name}: {result.error}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
