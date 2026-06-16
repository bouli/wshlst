from __future__ import annotations

from datetime import datetime

import pytest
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


def test_add_from_markdown_file_copies_body_and_records_source(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    source_file = tmp_path / "source.md"
    source_file.write_text("# Existing note\n\nDetails to do.\n", encoding="utf-8")

    exit_code = main(["add", "Use note", "--file", str(source_file)])

    assert exit_code == 0
    task_file = next((tmp_path / ".tasks").glob("*.md"))
    metadata, body = read_task(task_file)
    assert metadata["source"] == {"type": "file", "value": str(source_file)}
    assert body == "\n\n# Existing note\n\nDetails to do.\n"


def test_add_from_link_records_source_without_fetching(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    exit_code = main(["add", "Read reference", "--link", "https://example.com/task"])

    assert exit_code == 0
    task_file = next((tmp_path / ".tasks").glob("*.md"))
    metadata, body = read_task(task_file)
    assert metadata["source"] == {
        "type": "link",
        "value": "https://example.com/task",
    }
    assert body.strip() == ""


def test_add_stores_tags_priority_and_due_date(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    exit_code = main(
        [
            "add",
            "Tagged task",
            "--tag",
            "API Work",
            "--tag",
            "Docs",
            "--priority",
            "high",
            "--due",
            "2026-06-16",
        ]
    )

    assert exit_code == 0
    task_file = next((tmp_path / ".tasks").glob("*.md"))
    metadata, _ = read_task(task_file)
    assert metadata["tags"] == ["api-work", "docs"]
    assert metadata["priority"] == "high"
    assert metadata["due"] == "2026-06-16"


def test_add_invalid_priority_fails_clearly(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as error:
        main(["add", "Bad priority", "--priority", "urgent"])

    assert error.value.code == 2
    assert "invalid choice: 'urgent'" in capsys.readouterr().err
    assert not (tmp_path / ".tasks").exists()


def test_add_invalid_due_date_fails_clearly(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as error:
        main(["add", "Bad due", "--due", "2026-02-30"])

    assert error.value.code == 2
    assert "Invalid due date. Expected YYYY-MM-DD." in capsys.readouterr().err
    assert not (tmp_path / ".tasks").exists()


def test_add_empty_tag_fails_clearly(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as error:
        main(["add", "Bad tag", "--tag", "!!!"])

    assert error.value.code == 2
    assert "Tags must contain at least one letter or number." in capsys.readouterr().err
    assert not (tmp_path / ".tasks").exists()


def test_add_missing_source_file_fails_clearly(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SystemExit) as error:
        main(["add", "Missing source", "--file", "missing.md"])

    assert error.value.code == 2
    assert "source file does not exist: missing.md" in capsys.readouterr().err
    assert not (tmp_path / ".tasks").exists()


def test_add_file_and_link_are_mutually_exclusive(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    source_file = tmp_path / "source.md"
    source_file.write_text("Body\n", encoding="utf-8")

    with pytest.raises(SystemExit) as error:
        main(
            [
                "add",
                "Conflicting source",
                "--file",
                str(source_file),
                "--link",
                "https://example.com/task",
            ]
        )

    assert error.value.code == 2
    assert "not allowed with argument" in capsys.readouterr().err
    assert not (tmp_path / ".tasks").exists()
