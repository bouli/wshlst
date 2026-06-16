from __future__ import annotations

import pytest
import yaml

from task_manager.cli import main


def read_task(path):
    content = path.read_text(encoding="utf-8")
    _, frontmatter, body = content.split("---", 2)
    return yaml.safe_load(frontmatter), body


def test_list_repairs_missing_metadata_and_preserves_body(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "task_manager.documents.utc_now_iso", lambda: "2026-06-16T13:00:00Z"
    )
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = tasks_dir / "000001-repair-list.md"
    original_body = "\n\n# Body\n\nKeep exactly this.\n"
    task_path.write_text(
        "---\ntitle: Repair list\nstatus: todo\n---" + original_body,
        encoding="utf-8",
    )

    exit_code = main(["list"])

    assert exit_code == 0
    assert "000001 normal - todo Repair list" in capsys.readouterr().out
    metadata, body = read_task(task_path)
    assert metadata["id"] == "000001"
    assert metadata["created_at"] == "2026-06-16T13:00:00Z"
    assert metadata["updated_at"] == "2026-06-16T13:00:00Z"
    assert metadata["finished_at"] is None
    assert metadata["source"] == {"type": "manual", "value": None}
    assert metadata["tags"] == []
    assert metadata["priority"] == "normal"
    assert metadata["due"] is None
    assert body == original_body


def test_show_repairs_missing_frontmatter_without_losing_content(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "task_manager.documents.utc_now_iso", lambda: "2026-06-16T13:00:00Z"
    )
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = tasks_dir / "000002-existing-note.md"
    original_body = "# Existing note\n\nKeep this note.\n"
    task_path.write_text(original_body, encoding="utf-8")

    exit_code = main(["show", "existing-note"])

    assert exit_code == 0
    output = capsys.readouterr().out
    assert "id: '000002'" in output
    assert "title: existing note" in output
    assert output.endswith(f"\n\n{original_body}")
    _, body = read_task(task_path)
    assert body == f"\n\n{original_body}"


def test_update_finish_and_rm_repair_missing_metadata(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("task_manager.cli.utc_now_iso", lambda: "2026-06-16T14:00:00Z")
    monkeypatch.setattr(
        "task_manager.documents.utc_now_iso", lambda: "2026-06-16T13:00:00Z"
    )
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    update_path = tasks_dir / "000001-update-me.md"
    finish_path = tasks_dir / "000002-finish-me.md"
    rm_path = tasks_dir / "000003-archive-me.md"
    update_path.write_text("---\ntitle: Update me\n---\n\nBody\n", encoding="utf-8")
    finish_path.write_text("---\ntitle: Finish me\n---\n\nBody\n", encoding="utf-8")
    rm_path.write_text("---\ntitle: Archive me\n---\n\nBody\n", encoding="utf-8")

    assert main(["update", "update-me", "--priority", "high"]) == 0
    assert main(["finish", "finish-me"]) == 0
    assert main(["rm", "archive-me"]) == 0

    update_metadata, update_body = read_task(update_path)
    finish_metadata, finish_body = read_task(finish_path)
    rm_metadata, rm_body = read_task(rm_path)
    assert update_metadata["id"] == "000001"
    assert update_metadata["priority"] == "high"
    assert update_metadata["updated_at"] == "2026-06-16T14:00:00Z"
    assert finish_metadata["status"] == "done"
    assert finish_metadata["finished_at"] == "2026-06-16T14:00:00Z"
    assert rm_metadata["status"] == "archived"
    assert update_body == "\n\nBody\n"
    assert finish_body == "\n\nBody\n"
    assert rm_body == "\n\nBody\n"


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["show", "bad"], "Task file has malformed YAML frontmatter."),
        (["update", "bad", "--title", "New"], "Task file has malformed YAML frontmatter."),
        (["finish", "bad"], "Task file has malformed YAML frontmatter."),
        (["rm", "bad"], "Task file has malformed YAML frontmatter."),
    ],
)
def test_direct_commands_fail_clearly_for_unrecoverable_files(
    tmp_path, monkeypatch, capsys, argv, message
):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    (tasks_dir / "000001-bad.md").write_text(
        "---\ntitle: [broken\n---\nBody\n",
        encoding="utf-8",
    )

    with pytest.raises(SystemExit) as error:
        main(argv)

    assert error.value.code == 2
    assert message in capsys.readouterr().err


def test_list_invalid_due_before_fails_clearly(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as error:
        main(["list", "--due-before", "2026-02-30"])

    assert error.value.code == 2
    assert "Invalid due date. Expected YYYY-MM-DD." in capsys.readouterr().err
