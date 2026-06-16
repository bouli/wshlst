from __future__ import annotations

from task_manager.documents import format_task_path, next_task_id, slugify


def test_next_task_id_uses_highest_existing_prefix(tmp_path):
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    (tasks_dir / "000001-first.md").write_text("", encoding="utf-8")
    (tasks_dir / "000004-fourth.md").write_text("", encoding="utf-8")
    (tasks_dir / "notes.md").write_text("", encoding="utf-8")

    assert next_task_id(tasks_dir) == "000005"


def test_next_task_id_does_not_reuse_missing_lower_ids(tmp_path):
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    (tasks_dir / "000003-third.md").write_text("", encoding="utf-8")

    assert next_task_id(tasks_dir) == "000004"


def test_slugify_keeps_filenames_readable():
    assert slugify("Write API Docs!") == "write-api-docs"
    assert slugify("   ") == "task"


def test_format_task_path_adds_deterministic_suffix_for_collision(tmp_path):
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    (tasks_dir / "000001-write-docs.md").write_text("", encoding="utf-8")

    path = format_task_path(tasks_dir, "000001", "write-docs")

    assert path == tasks_dir / "000001-write-docs-2.md"
