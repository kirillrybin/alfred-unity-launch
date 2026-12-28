#!/usr/bin/env python3
"""Terminal launchers for the Unity Launch Alfred workflow."""

from __future__ import annotations

import os
import re
import shlex
import subprocess
from dataclasses import dataclass
from pathlib import Path

from unity_common import short_error

TERMINAL_ALIASES = {
    "iterm": "iterm2",
    "iterm2": "iterm2",
    "terminal": "terminal",
    "terminal.app": "terminal",
    "apple_terminal": "terminal",
    "custom": "custom",
    "other": "custom",
}
TERMINAL_NAMES = {"iterm2": "iTerm2", "terminal": "Terminal.app", "custom": "terminal"}

ITERM_SCRIPT = r'''
on run argv
  set cmd to item 1 of argv
  tell application id "com.googlecode.iterm2"
    activate
    if (count of windows) is 0 then
      set newWindow to (create window with default profile)
      set targetSession to (current session of newWindow)
    else
      tell current window
        set newTab to (create tab with default profile)
        set targetSession to (current session of newTab)
      end tell
    end if
    tell targetSession to write text cmd
  end tell
end run
'''

# Terminal.app exposes tabs as read-only in its scripting dictionary, so
# AppleScript cannot create a new tab. "do script" reliably opens a new window.
TERMINAL_SCRIPT = r'''
on run argv
  set cmd to item 1 of argv
  tell application id "com.apple.Terminal"
    activate
    do script cmd
  end tell
end run
'''

_PLACEHOLDER_RE = re.compile(r"\{(path|command)\}")


@dataclass
class LaunchResult:
    ok: bool
    error: str = ""
    permission_error: bool = False


def _env_value(*names: str) -> str:
    for name in names:
        value = os.environ.get(name)
        if value is not None and value.strip():
            return value.strip()
    return ""


def get_terminal_app() -> str:
    raw = _env_value("terminal_app", "TERMINAL_APP").lower() or "iterm2"
    return TERMINAL_ALIASES.get(raw, raw)


def get_custom_template() -> str:
    return _env_value("custom_terminal_command", "CUSTOM_TERMINAL_COMMAND")


def build_cd_command(root: Path) -> str:
    return f"cd {shlex.quote(str(root))}"


def render_custom_template(template: str, root: Path, command: str) -> str:
    path_quoted = shlex.quote(str(root))
    command_quoted = shlex.quote(command)

    def replace(match: re.Match) -> str:
        return path_quoted if match.group(1) == "path" else command_quoted

    return _PLACEHOLDER_RE.sub(replace, template)


def _run_osascript(script: str, args: list) -> LaunchResult:
    try:
        proc = subprocess.run(
            ["/usr/bin/osascript", "-e", script, "--", *args],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except subprocess.TimeoutExpired:
        return LaunchResult(False, "osascript timed out")
    except OSError as exc:
        return LaunchResult(False, str(exc))

    if proc.returncode == 0:
        return LaunchResult(True)

    error = proc.stderr or proc.stdout or ""
    lowered = error.lower()
    permission_error = (
        "-1743" in error
        or "not authorized to send apple events" in lowered
        or "not allowed to send apple events" in lowered
        or "not authorized" in lowered
    )
    return LaunchResult(
        False,
        short_error(error) or f"osascript exited with code {proc.returncode}",
        permission_error=permission_error,
    )


def launch_iterm(command: str) -> LaunchResult:
    return _run_osascript(ITERM_SCRIPT, [command])


def launch_terminal_app(command: str) -> LaunchResult:
    return _run_osascript(TERMINAL_SCRIPT, [command])


def launch_custom(template: str, root: Path, command: str) -> LaunchResult:
    rendered = render_custom_template(template, root, command)
    env = os.environ.copy()
    path_parts = [part for part in env.get("PATH", "").split(os.pathsep) if part]
    for extra in ("/opt/homebrew/bin", "/usr/local/bin"):
        if extra not in path_parts:
            path_parts.insert(0, extra)
    env["PATH"] = os.pathsep.join(path_parts)

    try:
        proc = subprocess.run(
            ["/bin/zsh", "-lc", rendered],
            capture_output=True,
            text=True,
            timeout=15,
            env=env,
        )
    except subprocess.TimeoutExpired:
        # The command may intentionally keep a process in the foreground.
        return LaunchResult(True)
    except OSError as exc:
        return LaunchResult(False, str(exc))

    if proc.returncode == 0:
        return LaunchResult(True)
    return LaunchResult(
        False,
        short_error(proc.stderr or proc.stdout) or f"command exited with code {proc.returncode}",
    )
