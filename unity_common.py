#!/usr/bin/env python3
"""Shared helpers for the Unity Launch Alfred workflow."""

from __future__ import annotations

import json
import os
import plistlib
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

HOME = Path.home()
HOME_REAL = Path(os.path.realpath(str(HOME)))
SCRIPT_DIR = Path(__file__).resolve().parent
ICON_PATH = SCRIPT_DIR / "icon.png"

HUB_DIR = HOME / "Library" / "Application Support" / "UnityHub"
HUB_PROJECTS_FILE = HUB_DIR / "projects-v1.json"
HUB_EDITORS_FILE = HUB_DIR / "editors-v2.json"
HUB_SECONDARY_INSTALL_FILE = HUB_DIR / "secondaryInstallPath.json"
UNITY_CLI = HOME / ".unity" / "bin" / "unity"

VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)([abfp])(\d+)$")
VERSION_IN_TEXT_RE = re.compile(r"\d+\.\d+\.\d+[abfp]\d+")
STAGE_RANK = {"a": 0, "b": 1, "f": 2, "p": 3}
PRUNE_DIRS = {"Library", "Temp", "Logs", "obj", "node_modules", "__pycache__"}
FALLBACK_MAX_DEPTH = 8


@dataclass
class Project:
    path: Path
    title: str
    version: str
    favorite: bool
    last_modified: float
    hub_known: bool = False


@dataclass
class Editor:
    version: str
    location: Path
    source: str = ""
    architecture: str = ""


def is_unity_project(path: Path) -> bool:
    try:
        root = Path(path)
        return (
            root.is_dir()
            and (root / "Assets").is_dir()
            and (root / "ProjectSettings" / "ProjectVersion.txt").is_file()
        )
    except OSError:
        return False


def read_project_version(root: Path) -> str:
    try:
        text = (Path(root) / "ProjectSettings" / "ProjectVersion.txt").read_text(
            encoding="utf-8", errors="replace"
        )
    except OSError:
        return ""
    for line in text.splitlines():
        match = re.match(r"^\s*m_EditorVersion:\s*(\S+)", line)
        if match:
            return match.group(1).strip()
    return ""


def display_path(path: Path) -> str:
    try:
        rel = Path(path).relative_to(HOME)
    except ValueError:
        return str(path)
    if str(rel) == ".":
        return "~"
    return "~/" + rel.as_posix()


def _real_path(path: Path) -> Path:
    return Path(os.path.realpath(str(path)))


def _is_under_home(path: Path) -> bool:
    try:
        _real_path(path).relative_to(HOME_REAL)
        return True
    except ValueError:
        return False


def _load_hub_projects() -> Dict[str, dict]:
    try:
        with HUB_PROJECTS_FILE.open("r", encoding="utf-8") as handle:
            document = json.load(handle)
    except (OSError, ValueError):
        return {}

    data = document.get("data", {}) if isinstance(document, dict) else {}
    raw_entries: List[Tuple[str, dict]] = []
    if isinstance(data, dict):
        for key, meta in data.items():
            if isinstance(meta, dict):
                raw_entries.append((str(key), meta))
    elif isinstance(data, list):
        for meta in data:
            if isinstance(meta, dict):
                raw_entries.append((str(meta.get("path") or ""), meta))

    result: Dict[str, dict] = {}
    for fallback_path, meta in raw_entries:
        raw_path = meta.get("path") or fallback_path
        if not raw_path:
            continue
        candidate = Path(str(raw_path)).expanduser()
        if not candidate.is_absolute() or not is_unity_project(candidate):
            continue
        real = _real_path(candidate)
        key = str(real)

        title = str(meta.get("title") or "").strip() or real.name
        version = str(meta.get("version") or "").strip()
        last_modified = 0.0
        raw_modified = meta.get("lastModified")
        if isinstance(raw_modified, (int, float)):
            last_modified = float(raw_modified) / 1000.0
        else:
            try:
                last_modified = real.stat().st_mtime
            except OSError:
                last_modified = 0.0

        result[key] = {
            "title": title,
            "version": version,
            "favorite": bool(meta.get("isFavorite")),
            "last_modified": last_modified,
        }
    return result


def _spotlight_project_roots() -> List[Path]:
    try:
        proc = subprocess.run(
            ["/usr/bin/mdfind", "kMDItemFSName == 'ProjectVersion.txt'"],
            capture_output=True,
            text=True,
            timeout=2.5,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []

    roots: List[Path] = []
    seen = set()
    for line in proc.stdout.splitlines():
        candidate = Path(line.strip())
        if candidate.name != "ProjectVersion.txt" or candidate.parent.name != "ProjectSettings":
            continue
        root = candidate.parent.parent
        if not _is_under_home(root) or not is_unity_project(root):
            continue
        real = _real_path(root)
        key = str(real)
        if key not in seen:
            seen.add(key)
            roots.append(real)
    return roots


def _walk_project_roots() -> List[Path]:
    roots: List[Path] = []
    seen = set()
    for current, dirs, _files in os.walk(HOME_REAL, followlinks=False):
        current_path = Path(current)
        try:
            depth = len(current_path.relative_to(HOME_REAL).parts)
        except ValueError:
            dirs[:] = []
            continue

        if is_unity_project(current_path):
            key = str(_real_path(current_path))
            if key not in seen:
                seen.add(key)
                roots.append(Path(key))
            dirs[:] = []
            continue

        if depth >= FALLBACK_MAX_DEPTH:
            dirs[:] = []
            continue

        dirs[:] = sorted(
            name for name in dirs if not name.startswith(".") and name not in PRUNE_DIRS
        )
    return roots


def discover_projects() -> List[Project]:
    hub = _load_hub_projects()
    spotlight_roots = _spotlight_project_roots()
    filesystem_roots = spotlight_roots if spotlight_roots else _walk_project_roots()

    records: Dict[str, Project] = {}

    for key, meta in hub.items():
        root = Path(key)
        version = read_project_version(root) or str(meta.get("version") or "")
        records[key] = Project(
            path=root,
            title=str(meta.get("title") or root.name),
            version=version,
            favorite=bool(meta.get("favorite")),
            last_modified=float(meta.get("last_modified") or 0.0),
            hub_known=True,
        )

    for root in filesystem_roots:
        key = str(_real_path(root))
        if key in records:
            continue
        try:
            modified = Path(key).stat().st_mtime
        except OSError:
            modified = 0.0
        records[key] = Project(
            path=Path(key),
            title=Path(key).name,
            version=read_project_version(Path(key)),
            favorite=False,
            last_modified=modified,
            hub_known=False,
        )

    projects = list(records.values())
    projects.sort(key=lambda p: (0 if p.favorite else 1, -p.last_modified, p.title.casefold()))
    return projects


def version_key(version: str) -> tuple:
    text = (version or "").strip()
    match = VERSION_RE.match(text)
    if not match:
        return (0, 0, 0, 0, -1, 0, text)
    major, minor, patch, stage, build = match.groups()
    return (
        1,
        int(major),
        int(minor),
        int(patch),
        STAGE_RANK.get(stage, 2),
        int(build),
        text,
    )


def is_stable_version(version: str) -> bool:
    match = VERSION_RE.match((version or "").strip())
    return bool(match) and match.group(4) in ("f", "p")


def _plist_version(app_path: Path) -> str:
    info = app_path / "Contents" / "Info.plist"
    try:
        with info.open("rb") as handle:
            document = plistlib.load(handle)
    except (OSError, plistlib.InvalidFileException, ValueError):
        return ""
    for key in ("CFBundleShortVersionString", "CFBundleVersion"):
        match = VERSION_IN_TEXT_RE.search(str(document.get(key) or ""))
        if match:
            return match.group(0)
    return ""


def _editor_version_for_path(app_path: Path) -> str:
    parent = app_path.parent.name
    if VERSION_RE.match(parent):
        return parent
    return _plist_version(app_path)


def _editors_from_cli() -> List[Editor]:
    if not UNITY_CLI.is_file():
        return []
    try:
        proc = subprocess.run(
            [str(UNITY_CLI), "editors", "--installed", "--format", "json"],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    try:
        document = json.loads(proc.stdout)
    except ValueError:
        return []

    editors: List[Editor] = []
    for item in document.get("data", []) if isinstance(document, dict) else []:
        if not isinstance(item, dict):
            continue
        version = str(item.get("version") or "").strip()
        location = str(item.get("location") or "").strip()
        if not version or not location:
            continue
        app_path = Path(location).expanduser()
        if not app_path.is_dir():
            continue
        editors.append(
            Editor(
                version=version,
                location=_real_path(app_path),
                source="cli",
                architecture=str(item.get("architecture") or ""),
            )
        )
    return editors


def _editors_from_scan() -> List[Editor]:
    candidates: List[Tuple[str, Path]] = []
    for pattern in (
        "/Applications/Unity/Hub/Editor/*/Unity.app",
        "/Applications/Unity/Unity.app",
        str(HOME / "Applications" / "Unity" / "Hub" / "Editor" / "*" / "Unity.app"),
        str(HOME / "Applications" / "Unity" / "Unity.app"),
    ):
        for match in sorted(Path("/").glob(pattern.lstrip("/"))):
            candidates.append((_editor_version_for_path(match), match))

    try:
        secondary = json.loads(HUB_SECONDARY_INSTALL_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        secondary = ""
    if isinstance(secondary, str) and secondary.strip():
        root = Path(secondary.strip()).expanduser()
        for pattern in ("*/Unity.app", "Hub/Editor/*/Unity.app", "Unity.app"):
            for match in sorted(root.glob(pattern)):
                candidates.append((_editor_version_for_path(match), match))

    try:
        with HUB_EDITORS_FILE.open("r", encoding="utf-8") as handle:
            hub_document = json.load(handle)
    except (OSError, ValueError):
        hub_document = {}
    for item in hub_document.get("data", []) if isinstance(hub_document, dict) else []:
        if not isinstance(item, dict):
            continue
        version = str(item.get("version") or "").strip()
        locations = item.get("location") or []
        if isinstance(locations, str):
            locations = [locations]
        for location in locations:
            app_path = Path(str(location)).expanduser()
            candidates.append((version or _editor_version_for_path(app_path), app_path))

    editors: List[Editor] = []
    for version, app_path in candidates:
        if not version or not app_path.is_dir():
            continue
        editors.append(Editor(version=version, location=_real_path(app_path), source="scan"))
    return editors


def find_installed_editors() -> List[Editor]:
    editors: List[Editor] = []
    seen = set()
    for editor in _editors_from_cli() + _editors_from_scan():
        key = str(editor.location)
        if key in seen:
            continue
        seen.add(key)
        editors.append(editor)
    return editors


def select_editor(project_version: str, editors: Iterable[Editor]) -> Tuple[Optional[Editor], bool]:
    available = list(editors)
    if not available:
        return None, False

    wanted = (project_version or "").strip()
    if wanted:
        for editor in available:
            if editor.version == wanted:
                return editor, True

    stable = [editor for editor in available if is_stable_version(editor.version)]
    pool = stable or available
    return max(pool, key=lambda editor: version_key(editor.version)), False


def short_error(text: str, limit: int = 200) -> str:
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    line = lines[-1] if lines else ""
    return line[:limit]


def notify(title: str, message: str) -> None:
    clean_title = " ".join(str(title).split())
    clean_message = " ".join(str(message).split())
    script = (
        "on run argv\n"
        "  display notification (item 2 of argv) with title (item 1 of argv)\n"
        "end run"
    )
    try:
        subprocess.run(
            ["/usr/bin/osascript", "-e", script, "--", clean_title, clean_message],
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        pass
    print(f"{clean_title}: {clean_message}", file=sys.stderr)
