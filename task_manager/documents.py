from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml


TASKS_DIR = ".tasks"


@dataclass(frozen=True)
class TaskDocument:
    title: str
    body: str = ""


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def task_metadata(title: str, *, timestamp: str | None = None) -> dict[str, object]:
    now = timestamp or utc_now_iso()
    return {
        "title": title,
        "status": "todo",
        "source": {"type": "manual", "value": None},
        "created_at": now,
        "updated_at": now,
        "finished_at": None,
        "priority": "normal",
        "tags": [],
        "due": None,
    }


def encode_task_markdown(metadata: dict[str, object], body: str = "") -> str:
    frontmatter = yaml.safe_dump(metadata, sort_keys=False, allow_unicode=False)
    return f"---\n{frontmatter}---\n\n{body}"


def create_manual_task(root: Path, task: TaskDocument) -> Path:
    tasks_dir = root / TASKS_DIR
    tasks_dir.mkdir(exist_ok=True)

    path = _next_manual_task_path(tasks_dir)
    path.write_text(encode_task_markdown(task_metadata(task.title), task.body), encoding="utf-8")
    return path


def _next_manual_task_path(tasks_dir: Path) -> Path:
    base = "task.md"
    candidate = tasks_dir / base
    if not candidate.exists():
        return candidate

    index = 2
    while True:
        candidate = tasks_dir / f"task-{index}.md"
        if not candidate.exists():
            return candidate
        index += 1
