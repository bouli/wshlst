from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from wshlst.documents import TASK_FILENAME_RE, TASKS_DIR

EXPLICIT_ID_RE = re.compile(r"^task\((?P<id>\d{6})\)$")
BARE_NUMERIC_RE = re.compile(r"^\d+$")


class TaskReferenceError(ValueError):
    pass


@dataclass(frozen=True)
class ResolvedTask:
    path: Path
    task_id: str
    slug: str


def resolve_task_reference(root: Path, reference: str) -> ResolvedTask:
    if BARE_NUMERIC_RE.match(reference):
        raise TaskReferenceError(
            "Bare numeric task IDs are not supported; use task(000001)."
        )

    tasks_dir = root / TASKS_DIR
    path_reference = Path(reference)
    if path_reference.suffix == ".md" or path_reference.parent != Path("."):
        candidate = (
            path_reference if path_reference.is_absolute() else root / path_reference
        )
        return _resolve_path(candidate)

    explicit_id = EXPLICIT_ID_RE.match(reference)
    if explicit_id:
        return _resolve_unique(
            tasks_dir.glob(f"{explicit_id.group('id')}-*.md"),
            f"No task found for {reference}.",
            f"Multiple tasks found for {reference}.",
        )

    return _resolve_unique(
        tasks_dir.glob(f"*-{reference}.md"),
        f"No task found for slug '{reference}'.",
        f"Multiple tasks found for slug '{reference}'.",
    )


def _resolve_path(path: Path) -> ResolvedTask:
    if not path.exists():
        raise TaskReferenceError(f"Task file does not exist: {path}")
    if not path.is_file():
        raise TaskReferenceError(f"Task reference is not a file: {path}")

    match = TASK_FILENAME_RE.match(path.name)
    if not match:
        raise TaskReferenceError(
            f"Task file must be named like 000001-slug.md: {path.name}"
        )
    return ResolvedTask(path=path, task_id=match.group("id"), slug=match.group("slug"))


def _resolve_unique(
    paths: object, missing_message: str, ambiguous_message: str
) -> ResolvedTask:
    matches = sorted(Path(path) for path in paths)
    if not matches:
        raise TaskReferenceError(missing_message)
    if len(matches) > 1:
        raise TaskReferenceError(ambiguous_message)
    return _resolve_path(matches[0])
