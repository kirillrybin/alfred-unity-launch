# Unity Launch

An Alfred workflow for finding local Unity projects and opening them in Unity Editor, JetBrains Rider, or a terminal at the project root.

## Features

- `u` lists all local Unity projects found on your Mac, including archived ones.
- Type after `u` to filter by project name, path, or Unity version, for example `u oel` or `u 6000.2`.
- Exact Unity Editor version matching, with a fallback to the newest installed stable editor.
- Terminal selection: iTerm2, Terminal.app, or a custom command.

## Actions

| Action | Result |
|---|---|
| `Enter` | Open in Unity Editor |
| `Cmd+Enter` | Open in Rider |
| `Option+Enter` | Open a terminal in the project root |

## Installation

1. Download the latest `.alfredworkflow` file from [Releases](https://github.com/kirillrybin/alfred-unity-launch/releases/latest).
2. Double-click the downloaded file to import it into Alfred.

Or use GitHub CLI:

```bash
gh release download --repo kirillrybin/alfred-unity-launch --pattern '*.alfredworkflow'
open Unity-Launch-*.alfredworkflow
```

Requires Alfred with Powerpack.

## Project discovery

Unity Launch combines:

- the Unity Hub project registry;
- Spotlight matches for `ProjectSettings/ProjectVersion.txt`;
- a bounded home-folder scan if Spotlight is unavailable.

A folder is included only when it is an existing project with `Assets` and `ProjectSettings/ProjectVersion.txt`.

## Unity Editor selection

Unity Launch prefers an exact match for the project's `m_EditorVersion`. If no matching editor is installed, it uses the newest installed stable editor and marks the mismatch in the subtitle. Rider always receives the project root; no Unity version match is needed.

## Terminal settings

Open Alfred Preferences -> Workflows -> Unity Launch -> Configure Workflow.

- **Terminal**: choose iTerm2, Terminal.app, or Other (custom command).
- **Command for "Other"**: a shell command run through `/bin/zsh -lc` that opens a terminal window or tab in the project root.

Placeholders:

- `{path}`: project root quoted for the shell.
- `{command}`: ready-to-run `cd` command quoted as a single shell argument.

Examples:

```text
Ghostty: open -na Ghostty --args --working-directory={path} -e /bin/zsh -lc {command}
Alacritty: open -na Alacritty --args --working-directory {path} -e /bin/zsh -lc {command}
WezTerm: wezterm start --cwd {path} -- /bin/zsh -lc {command}
kitty: open -na kitty --args --directory {path} /bin/zsh -lc {command}
```

iTerm2 opens a new tab in the current window, or a new window if none are open. Terminal.app opens a new window because its AppleScript API cannot create tabs. macOS may ask for Automation permission the first time Alfred controls iTerm2 or Terminal.

## Development

Runtime files are `info.plist`, `icon.png`, and the Python scripts in the repository root. They use only the Python 3 standard library.

Build the installable package locally:

```bash
./scripts/package.sh
```

The output is written to `dist/Unity-Launch-<version>.alfredworkflow`.

## Releases

1. Update `version` in `info.plist`.
2. Commit the change and push `main`.
3. Create and push a matching tag, for example `git tag v1.0.0 && git push origin v1.0.0`.

The GitHub Actions workflow verifies that the tag matches `info.plist`, packages the workflow, and publishes a GitHub Release with the `.alfredworkflow` asset.
