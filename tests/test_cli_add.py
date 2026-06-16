from __future__ import annotations

from datetime import datetime

import yaml

from task_manager.cli import main


def read_task(path):
    content = path.read_text(encoding="utf-8")
    _, frontmatter, body = content.split("---", 2)
    return yaml.safe_load(frontmatter), body


def test_add_creates_tasks_directory_and_manual_task(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    exit_code = main(["add", "Write docs"])

    assert exit_code == 0
    task_files = list((tmp_path / ".tasks").glob("*.md"))
    assert len(task_files) == 1
    assert task_files[0].name == "000001-write-docs.md"

    metadata, body = read_task(task_files[0])
    assert metadata["id"] == "000001"
    assert metadata["title"] == "Write docs"
    assert metadata["status"] == "todo"
    assert metadata["source"] == {"type": "manual", "value": None}
    assert metadata["priority"] == "normal"
    assert metadata["tags"] == []
    assert metadata["due"] is None
    assert metadata["finished_at"] is None
    assert body.strip() == ""


def test_add_stores_utc_iso_timestamps(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    main(["add", "Timestamped task"])

    task_file = next((tmp_path / ".tasks").glob("*.md"))
    metadata, _ = read_task(task_file)

    assert metadata["created_at"].endswith("Z")
    assert metadata["updated_at"] == metadata["created_at"]
    datetime.fromisoformat(metadata["created_at"].replace("Z", "+00:00"))
