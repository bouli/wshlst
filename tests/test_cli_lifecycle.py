from __future__ import annotations

import yaml

from task_manager.cli import main
from task_manager.documents import encode_task_markdown, task_metadata


def read_task(path):
    content = path.read_text(encoding="utf-8")
    _, frontmatter, body = content.split("---", 2)
    return yaml.safe_load(frontmatter), body


def write_task(
    tasks_dir,
    filename,
    *,
    title="Lifecycle task",
    status="todo",
    body="Body\n",
    timestamp="2026-06-16T12:00:00Z",
):
    metadata = task_metadata(title, task_id=filename[:6], timestamp=timestamp)
    metadata["status"] = status
    path = tasks_dir / filename
    path.write_text(encode_task_markdown(metadata, body), encoding="utf-8")
    return path


def test_finish_marks_task_done_in_place_and_sets_timestamps(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("task_manager.cli.utc_now_iso", lambda: "2026-06-16T13:00:00Z")
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(tasks_dir, "000001-lifecycle-task.md")

    exit_code = main(["finish", "lifecycle-task"])

    assert exit_code == 0
    assert task_path.exists()
    assert sorted(path.name for path in tasks_dir.glob("*.md")) == [
        "000001-lifecycle-task.md"
    ]
    metadata, body = read_task(task_path)
    assert metadata["status"] == "done"
    assert metadata["updated_at"] == "2026-06-16T13:00:00Z"
    assert metadata["finished_at"] == "2026-06-16T13:00:00Z"
    assert body == "\n\nBody\n"


def test_rm_archives_task_in_place_without_deleting_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("task_manager.cli.utc_now_iso", lambda: "2026-06-16T14:00:00Z")
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(tasks_dir, "000001-remove-me.md")

    exit_code = main(["rm", str(task_path)])

    assert exit_code == 0
    assert task_path.exists()
    metadata, body = read_task(task_path)
    assert metadata["status"] == "archived"
    assert metadata["updated_at"] == "2026-06-16T14:00:00Z"
    assert metadata["finished_at"] is None
    assert body == "\n\nBody\n"


def test_lifecycle_commands_accept_explicit_id_references(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    first_path = write_task(tasks_dir, "000001-first-task.md")
    second_path = write_task(tasks_dir, "000002-second-task.md")

    assert main(["finish", "task(000001)"]) == 0
    assert main(["rm", "task(000002)"]) == 0

    first_metadata, _ = read_task(first_path)
    second_metadata, _ = read_task(second_path)
    assert first_metadata["status"] == "done"
    assert second_metadata["status"] == "archived"


def test_finished_and_archived_tasks_move_to_filtered_list_views(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    write_task(tasks_dir, "000001-active-task.md", title="Active task")
    write_task(tasks_dir, "000002-done-task.md", title="Done task")
    write_task(tasks_dir, "000003-archived-task.md", title="Archived task")

    assert main(["finish", "done-task"]) == 0
    capsys.readouterr()
    assert main(["rm", "archived-task"]) == 0
    capsys.readouterr()

    main(["list"])
    output = capsys.readouterr().out
    assert "Active task" in output
    assert "Done task" not in output
    assert "Archived task" not in output

    main(["list", "--done"])
    output = capsys.readouterr().out
    assert "done Done task" in output
    assert "Active task" not in output
    assert "Archived task" not in output

    main(["list", "--archived"])
    output = capsys.readouterr().out
    assert "archived Archived task" in output
    assert "Active task" not in output
    assert "Done task" not in output

    main(["list", "--all"])
    output = capsys.readouterr().out
    assert "Active task" in output
    assert "Done task" in output
    assert "Archived task" in output
