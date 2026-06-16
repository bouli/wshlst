from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import yaml

TASKS_DIR = ".tasks"
TASK_FILENAME_RE = re.compile(r"^(?P<id>\d{6})-(?P<slug>.+)\.md$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VALID_STATUSES = {"todo", "done", "archived"}
VALID_PRIORITIES = {"low", "normal", "high"}


class TaskMetadataError(ValueError):
    pass


@dataclass(frozen=True)
class TaskSource:
    type: str = "manual"
    value: str | None = None


@dataclass(frozen=True)
class TaskDocument:
    title: str
    body: str = ""
    source: TaskSource = TaskSource()
    tags: tuple[str, ...] = ()
    priority: str = "normal"
    due: str | None = None


@dataclass(frozen=True)
class StoredTask:
    path: Path
    metadata: dict[str, object]
    body: str


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def task_metadata(
    title: str,
    *,
    task_id: str | None = None,
    source: TaskSource | None = None,
    tags: list[str] | tuple[str, ...] | None = None,
    priority: str = "normal",
    due: str | None = None,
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
        "priority": validate_priority(priority),
        "tags": normalize_tags(tags or []),
        "due": validate_due(due),
    }
    if task_id is not None:
        metadata = {"id": task_id, **metadata}
    validate_metadata(metadata)
    return metadata


def encode_task_markdown(metadata: dict[str, object], body: str = "") -> str:
    validate_metadata(metadata)
    frontmatter = yaml.safe_dump(metadata, sort_keys=False, allow_unicode=False)
    return f"---\n{frontmatter}---\n\n{body}"


def decode_task_markdown(content: str) -> tuple[dict[str, object], str]:
    frontmatter, body = _split_frontmatter(content)
    loaded = _load_frontmatter(frontmatter)
    if not isinstance(loaded, dict):
        raise TaskMetadataError("Task frontmatter must be a YAML mapping.")

    validate_metadata(loaded)
    return loaded, body


def repair_task_markdown(
    path: Path, content: str
) -> tuple[dict[str, object], str, bool]:
    try:
        frontmatter, body = _split_frontmatter(content)
        loaded = _load_frontmatter(frontmatter)
        if not isinstance(loaded, dict):
            raise TaskMetadataError("Task frontmatter must be a YAML mapping.")
        metadata = dict(loaded)
    except TaskMetadataError as error:
        if content.startswith("---"):
            raise error
        metadata = {}
        body = f"\n\n{content}"

    repaired_metadata = _repair_metadata(path, metadata)
    repaired = repaired_metadata != metadata
    validate_metadata(repaired_metadata)
    return repaired_metadata, body, repaired


def create_manual_task(root: Path, task: TaskDocument) -> Path:
    tasks_dir = root / TASKS_DIR
    tasks_dir.mkdir(exist_ok=True)

    task_id = next_task_id(tasks_dir)
    path = format_task_path(tasks_dir, task_id, slugify(task.title))
    path.write_text(
        encode_task_markdown(
            task_metadata(
                task.title,
                task_id=task_id,
                source=task.source,
                tags=task.tags,
                priority=task.priority,
                due=task.due,
            ),
            task.body,
        ),
        encoding="utf-8",
    )
    return path


def read_task(path: Path) -> StoredTask:
    content = path.read_text(encoding="utf-8")
    metadata, body, repaired = repair_task_markdown(path, content)
    if repaired:
        path.write_text(encode_task_markdown_segment(metadata, body), encoding="utf-8")
    return StoredTask(path=path, metadata=metadata, body=body)


def read_tasks(root: Path) -> list[StoredTask]:
    tasks_dir = root / TASKS_DIR
    if not tasks_dir.exists():
        return []
    return [read_task(path) for path in sorted(tasks_dir.glob("*.md"))]


def write_task(path: Path, metadata: dict[str, object], body: str) -> None:
    path.write_text(encode_task_markdown(metadata, body), encoding="utf-8")


def encode_task_markdown_segment(metadata: dict[str, object], body: str) -> str:
    validate_metadata(metadata)
    frontmatter = yaml.safe_dump(metadata, sort_keys=False, allow_unicode=False)
    return f"---\n{frontmatter}---{body}"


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


def normalize_tags(tags: list[str] | tuple[str, ...]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for tag in tags:
        normalized_tag = re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-")
        if not normalized_tag:
            raise TaskMetadataError("Tags must contain at least one letter or number.")
        if normalized_tag not in seen:
            normalized.append(normalized_tag)
            seen.add(normalized_tag)
    return normalized


def validate_status(status: object) -> str:
    if status not in VALID_STATUSES:
        allowed = ", ".join(sorted(VALID_STATUSES))
        raise TaskMetadataError(
            f"Invalid status '{status}'. Expected one of: {allowed}."
        )
    return str(status)


def validate_priority(priority: object) -> str:
    if priority not in VALID_PRIORITIES:
        allowed = ", ".join(sorted(VALID_PRIORITIES))
        raise TaskMetadataError(
            f"Invalid priority '{priority}'. Expected one of: {allowed}."
        )
    return str(priority)


def validate_due(due: object) -> str | None:
    if due is None:
        return None
    if not isinstance(due, str) or not DATE_RE.match(due):
        raise TaskMetadataError("Invalid due date. Expected YYYY-MM-DD.")
    try:
        date.fromisoformat(due)
    except ValueError as error:
        raise TaskMetadataError("Invalid due date. Expected YYYY-MM-DD.") from error
    return due


def validate_metadata(metadata: dict[str, object]) -> None:
    required_fields = {
        "id",
        "title",
        "status",
        "created_at",
        "updated_at",
        "finished_at",
        "source",
        "tags",
        "priority",
        "due",
    }
    missing = sorted(required_fields - metadata.keys())
    if missing:
        raise TaskMetadataError(f"Task metadata is missing: {', '.join(missing)}.")

    validate_status(metadata["status"])
    validate_priority(metadata["priority"])
    validate_due(metadata["due"])

    if not isinstance(metadata["id"], str) or not re.fullmatch(
        r"\d{6}", metadata["id"]
    ):
        raise TaskMetadataError("Task id must be a 6-digit string.")
    if not isinstance(metadata["title"], str) or not metadata["title"]:
        raise TaskMetadataError("Task title must be a non-empty string.")

    source = metadata["source"]
    if not isinstance(source, dict) or source.get("type") not in {
        "manual",
        "file",
        "link",
    }:
        raise TaskMetadataError("Task source must identify manual, file, or link.")
    if source.get("type") == "manual" and source.get("value") is not None:
        raise TaskMetadataError("Manual task source value must be empty.")
    if source.get("type") in {"file", "link"} and not isinstance(
        source.get("value"), str
    ):
        raise TaskMetadataError("File and link task sources must include a value.")

    tags = metadata["tags"]
    if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
        raise TaskMetadataError("Task tags must be a list of strings.")
    if tags != normalize_tags(tags):
        raise TaskMetadataError("Task tags must be normalized lowercase slug strings.")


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


def _split_frontmatter(content: str) -> tuple[str, str]:
    if not content.startswith("---\n"):
        raise TaskMetadataError("Task file is missing YAML frontmatter.")

    try:
        _, frontmatter, body = content.split("---", 2)
    except ValueError as error:
        raise TaskMetadataError("Task file has malformed YAML frontmatter.") from error

    return frontmatter, body


def _load_frontmatter(frontmatter: str) -> object:
    try:
        return yaml.safe_load(frontmatter)
    except yaml.YAMLError as error:
        raise TaskMetadataError("Task file has malformed YAML frontmatter.") from error


def _repair_metadata(path: Path, metadata: dict[str, object]) -> dict[str, object]:
    repaired = dict(metadata)
    filename = TASK_FILENAME_RE.match(path.name)
    if "id" not in repaired:
        if not filename:
            raise TaskMetadataError(
                f"Cannot repair task id from filename: {path.name}."
            )
        repaired["id"] = filename.group("id")

    now = utc_now_iso()
    repaired.setdefault("title", _title_from_filename(path))
    repaired.setdefault("status", "todo")
    repaired.setdefault("created_at", now)
    repaired.setdefault("updated_at", repaired["created_at"])
    repaired.setdefault("finished_at", None)
    repaired.setdefault("source", {"type": "manual", "value": None})
    repaired.setdefault("tags", [])
    repaired.setdefault("priority", "normal")
    repaired.setdefault("due", None)
    return repaired


def _title_from_filename(path: Path) -> str:
    match = TASK_FILENAME_RE.match(path.name)
    if not match:
        return path.stem or "Task"
    return match.group("slug").replace("-", " ") or "Task"
