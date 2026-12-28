#!/usr/bin/env python3
"""Alfred Script Filter: list local Unity projects."""

from __future__ import annotations

import json
import re
import sys
from typing import List, Optional

from unity_common import (
    ICON_PATH,
    Editor,
    Project,
    discover_projects,
    display_path,
    find_installed_editors,
    select_editor,
    short_error,
)

ICON = str(ICON_PATH)
WORD_RE = re.compile(r"[a-z0-9]+")


def _title_words(text: str) -> List[str]:
    return WORD_RE.findall(text.casefold())


def match_score(project: Project, tokens: List[str]) -> Optional[int]:
    title = project.title.casefold()
    path_display = display_path(project.path).casefold()
    full_path = str(project.path).casefold()
    version = project.version.casefold()
    haystack = f"{title}\n{path_display}\n{full_path}\n{version}"

    title_words = _title_words(title)
    path_words = set(_title_words(path_display))

    total = 0
    for token in tokens:
        if token not in haystack:
            return None
        if title.startswith(token):
            score = 0
        elif any(word.startswith(token) for word in title_words):
            score = 1
        elif token in title:
            score = 2
        elif token in version:
            score = 3
        elif any(word.startswith(token) for word in path_words):
            score = 4
        else:
            score = 5
        total += score
    return total


def _filter_projects(projects: List[Project], query: str) -> List[Project]:
    tokens = [token.casefold() for token in query.split() if token.strip()]
    if not tokens:
        return projects

    matched = []
    for project in projects:
        score = match_score(project, tokens)
        if score is not None:
            matched.append((score, project))
    matched.sort(
        key=lambda pair: (
            pair[0],
            0 if pair[1].favorite else 1,
            -pair[1].last_modified,
            pair[1].title.casefold(),
        )
    )
    return [project for _score, project in matched]


def _subtitle(project: Project, editor: Optional[Editor], exact: bool) -> str:
    path = display_path(project.path)
    if editor is None:
        if project.version:
            return f"project {project.version}: Unity Editor not found · {path}"
        return f"Unity Editor not found · {path}"
    if exact or not project.version:
        return f"Unity {editor.version} · {path}"
    return f"project {project.version} -> Unity {editor.version} · {path}"


def _project_item(project: Project, editors: List[Editor]) -> dict:
    editor, exact = select_editor(project.version, editors)
    arg = str(project.path)
    subtitle = _subtitle(project, editor, exact)
    largetype = f"{project.title}\n{project.path}"
    if project.version:
        largetype += f"\nUnity {project.version}"
    return {
        "uid": arg,
        "title": project.title,
        "subtitle": subtitle,
        "arg": arg,
        "valid": True,
        "autocomplete": project.title,
        "icon": {"path": ICON},
        "text": {"copy": arg, "largetype": largetype},
        "mods": {
            "cmd": {
                "valid": True,
                "arg": arg,
                "subtitle": "Open in Rider",
            },
            "alt": {
                "valid": True,
                "arg": arg,
                "subtitle": "Open terminal in project root",
            },
        },
    }


def _empty_item(title: str, subtitle: str) -> dict:
    return {
        "title": title,
        "subtitle": subtitle,
        "valid": False,
        "icon": {"path": ICON},
    }


def build_items(query: str) -> List[dict]:
    projects = discover_projects()
    if not projects:
        return [
            _empty_item(
                "No Unity projects found",
                "Check that your projects are in your home folder or in Unity Hub",
            )
        ]

    filtered = _filter_projects(projects, query)
    if not filtered:
        return [_empty_item("No matches", f'No Unity projects matching "{query.strip()}"')]

    editors = find_installed_editors()
    return [_project_item(project, editors) for project in filtered]


def main() -> int:
    query = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else ""
    try:
        items = build_items(query)
    except Exception as exc:  # Keep Alfred usable even if a source fails unexpectedly.
        items = [_empty_item("Failed to search for Unity projects", short_error(str(exc)) or "Unknown error")]
    sys.stdout.write(json.dumps({"items": items}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
