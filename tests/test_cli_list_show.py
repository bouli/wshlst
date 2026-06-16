from __future__ import annotations

import pytest

from task_manager.cli import main
from task_manager.documents import encode_task_markdown, task_metadata


def write_task(
    tasks_dir,
    filename,
    *,
    title,
    status="todo",
    priority="normal",
    due=None,
    tags=None,
    created_at="2026-06-16T12:00:00Z",
    body="",
):
    metadata = task_metadata(
        title,
        task_id=filename[:6],
        tags=tags or [],
        priority=priority,
        due=due,
        timestamp=created_at,
    )
    metadata["status"] = status
    path = tasks_dir / filename
    path.write_text(encode_task_markdown(metadata, body), encoding="utf-8")
    return path


def test_list_shows_todo_tasks_by_default(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    write_task(tasks_dir, "000001-active.md", title="Active")
    write_task(tasks_dir, "000002-done.md", title="Done", status="done")
    write_task(tasks_dir, "000003-archived.md", title="Archived", status="archived")

    exit_code = main(["list"])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "000001 normal - todo Active" in output
    assert "Done" not in output
    assert "Archived" not in output


def test_list_status_filters(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    write_task(tasks_dir, "000001-active.md", title="Active")
    write_task(tasks_dir, "000002-done.md", title="Done", status="done")
    write_task(tasks_dir, "000003-archived.md", title="Archived", status="archived")

    main(["list", "--all"])
    assert [line.split(maxsplit=4)[4] for line in capsys.readouterr().out.splitlines()] == [
        "Active",
        "Done",
        "Archived",
    ]

    main(["list", "--done"])
    assert capsys.readouterr().out.strip().endswith("done Done")

    main(["list", "--archived"])
    assert capsys.readouterr().out.strip().endswith("archived Archived")


def test_list_metadata_filters(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    write_task(
        tasks_dir,
        "000001-api.md",
        title="API",
        priority="high",
        due="2026-06-15",
        tags=["api"],
    )
    write_task(
        tasks_dir,
        "000002-docs.md",
        title="Docs",
        priority="low",
        due="2026-06-20",
        tags=["docs"],
    )

    main(["list", "--tag", "API", "--priority", "high", "--due-before", "2026-06-16"])

    output = capsys.readouterr().out
    assert "API [#api]" in output
    assert "Docs" not in output


def test_list_sorts_by_due_priority_and_created_time(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    write_task(
        tasks_dir,
        "000001-no-due.md",
        title="No due",
        priority="high",
        created_at="2026-06-16T10:00:00Z",
    )
    write_task(
        tasks_dir,
        "000002-normal.md",
        title="Normal priority",
        priority="normal",
        due="2026-06-15",
        created_at="2026-06-16T09:00:00Z",
    )
    write_task(
        tasks_dir,
        "000003-high.md",
        title="High priority",
        priority="high",
        due="2026-06-15",
        created_at="2026-06-16T11:00:00Z",
    )
    write_task(
        tasks_dir,
        "000004-earliest.md",
        title="Earliest due",
        priority="low",
        due="2026-06-14",
        created_at="2026-06-16T12:00:00Z",
    )

    main(["list"])

    titles = [line.split(maxsplit=4)[4] for line in capsys.readouterr().out.splitlines()]
    assert titles == ["Earliest due", "High priority", "Normal priority", "No due"]


def test_show_prints_task_file_by_reference(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(
        tasks_dir,
        "000001-read-me.md",
        title="Read me",
        tags=["docs"],
        body="# Details\n\nBody text.\n",
    )

    exit_code = main(["show", "task(000001)"])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert output == task_path.read_text(encoding="utf-8")
    assert "title: Read me" in output
    assert "# Details\n\nBody text." in output


def test_show_invalid_reference_fails_clearly(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".tasks").mkdir()

    with pytest.raises(SystemExit) as error:
        main(["show", "000001"])

    assert error.value.code == 2
    assert "Bare numeric task IDs are not supported" in capsys.readouterr().err
