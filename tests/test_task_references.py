from __future__ import annotations

import pytest

from task_manager.references import TaskReferenceError, resolve_task_reference


def write_task(tasks_dir, name):
    path = tasks_dir / name
    path.write_text("---\ntitle: Example\n---\n\n", encoding="utf-8")
    return path


def test_resolves_task_by_slug(tmp_path):
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(tasks_dir, "000001-write-docs.md")

    resolved = resolve_task_reference(tmp_path, "write-docs")

    assert resolved.path == task_path
    assert resolved.task_id == "000001"
    assert resolved.slug == "write-docs"


def test_resolves_task_by_markdown_path(tmp_path):
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(tasks_dir, "000002-write-tests.md")

    resolved = resolve_task_reference(tmp_path, ".tasks/000002-write-tests.md")

    assert resolved.path == task_path
    assert resolved.task_id == "000002"
    assert resolved.slug == "write-tests"


def test_resolves_task_by_explicit_id_reference(tmp_path):
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(tasks_dir, "000003-ship-cli.md")

    resolved = resolve_task_reference(tmp_path, "task(000003)")

    assert resolved.path == task_path
    assert resolved.task_id == "000003"
    assert resolved.slug == "ship-cli"


def test_rejects_bare_numeric_references(tmp_path):
    with pytest.raises(TaskReferenceError, match="use task\\(000001\\)"):
        resolve_task_reference(tmp_path, "000001")


def test_missing_reference_has_clear_error(tmp_path):
    (tmp_path / ".tasks").mkdir()

    with pytest.raises(TaskReferenceError, match="No task found"):
        resolve_task_reference(tmp_path, "missing-task")
