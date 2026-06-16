from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
import re

import yaml


TASKS_DIR = ".tasks"
TASK_FILENAME_RE = re.compile(r"^(?P<id>\d{6})-(?P<slug>.+)\.md$")


@dataclass(frozen=True)
class TaskSource:
    type: str = "manual"
    value: str | None = None


@dataclass(frozen=True)
class TaskDocument:
    title: str
    body: str = ""
    source: TaskSource = TaskSource()


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def task_metadata(
    title: str,
    *,
    task_id: str | None = None,
    source: TaskSource | None = None,
    timestamp: str | None = None,
) -> dict[str, object]:
    now = timestamp or utc_now_iso()
    task_source = source or TaskSource()
    metadata: dict[str, object] = {
        "title": title,
        "status": "todo",
        "source": {"type": task_source.type, "value": task_source.value},
        "created_at": now,
        "updated_at": now,
        "finished_at": None,
        "priority": "normal",
        "tags": [],
        "due": None,
    }
    if task_id is not None:
        metadata = {"id": task_id, **metadata}
    return metadata


def encode_task_markdown(metadata: dict[str, object], body: str = "") -> str:
    frontmatter = yaml.safe_dump(metadata, sort_keys=False, allow_unicode=False)
    return f"---\n{frontmatter}---\n\n{body}"


def create_manual_task(root: Path, task: TaskDocument) -> Path:
    tasks_dir = root / TASKS_DIR
    tasks_dir.mkdir(exist_ok=True)

    task_id = next_task_id(tasks_dir)
    path = format_task_path(tasks_dir, task_id, slugify(task.title))
    path.write_text(
        encode_task_markdown(
            task_metadata(task.title, task_id=task_id, source=task.source), task.body
        ),
        encoding="utf-8",
    )
    return path


def next_task_id(tasks_dir: Path) -> str:
    highest_id = 0
    for path in tasks_dir.glob("*.md"):
        match = TASK_FILENAME_RE.match(path.name)
        if match:
            highest_id = max(highest_id, int(match.group("id")))
    return f"{highest_id + 1:06d}"


def slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug or "task"


def format_task_path(tasks_dir: Path, task_id: str, slug: str) -> Path:
    candidate = tasks_dir / f"{task_id}-{slug}.md"
    if not candidate.exists():
        return candidate

    suffix = 2
    while True:
        candidate = tasks_dir / f"{task_id}-{slug}-{suffix}.md"
        if not candidate.exists():
            return candidate
        suffix += 1
