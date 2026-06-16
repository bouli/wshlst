from __future__ import annotations

import pytest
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
    title="Original title",
    body="Original body\n",
    tags=None,
    priority="normal",
    due=None,
    timestamp="2026-06-16T12:00:00Z",
):
    metadata = task_metadata(
        title,
        task_id=filename[:6],
        tags=tags or [],
        priority=priority,
        due=due,
        timestamp=timestamp,
    )
    path = tasks_dir / filename
    path.write_text(encode_task_markdown(metadata, body), encoding="utf-8")
    return path


def test_update_title_does_not_rename_task_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("task_manager.cli.utc_now_iso", lambda: "2026-06-16T13:00:00Z")
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(tasks_dir, "000001-original-title.md")

    exit_code = main(["update", "original-title", "--title", "Better title"])

    assert exit_code == 0
    assert task_path.exists()
    assert sorted(path.name for path in tasks_dir.glob("*.md")) == [
        "000001-original-title.md"
    ]
    metadata, body = read_task(task_path)
    assert metadata["title"] == "Better title"
    assert metadata["updated_at"] == "2026-06-16T13:00:00Z"
    assert body == "\n\nOriginal body\n"


def test_update_replaces_body_from_direct_text(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(tasks_dir, "000001-write-docs.md")

    exit_code = main(["update", "task(000001)", "--body", "# New\n\nDetails."])

    assert exit_code == 0
    metadata, body = read_task(task_path)
    assert metadata["source"] == {"type": "manual", "value": None}
    assert body == "\n\n# New\n\nDetails."


def test_update_replaces_body_from_markdown_file(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(tasks_dir, "000001-write-docs.md")
    source = tmp_path / "replacement.md"
    source.write_text("# Replacement\n\nCopied.\n", encoding="utf-8")

    exit_code = main(["update", str(task_path), "--file", str(source)])

    assert exit_code == 0
    metadata, body = read_task(task_path)
    assert metadata["source"] == {"type": "file", "value": str(source)}
    assert body == "\n\n# Replacement\n\nCopied.\n"


def test_update_replaces_link_reference_without_fetching(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(tasks_dir, "000001-read-reference.md", body="Old body\n")

    exit_code = main(
        ["update", "read-reference", "--link", "https://example.com/new-task"]
    )

    assert exit_code == 0
    metadata, body = read_task(task_path)
    assert metadata["source"] == {
        "type": "link",
        "value": "https://example.com/new-task",
    }
    assert body == "\n\n"


def test_update_replaces_tags_priority_and_due_date(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    task_path = write_task(
        tasks_dir,
        "000001-plan-api.md",
        tags=["old"],
        priority="low",
        due="2026-06-30",
    )

    exit_code = main(
        [
            "update",
            "plan-api",
            "--tag",
            "API Work",
            "--tag",
            "Docs",
            "--priority",
            "high",
            "--due",
            "2026-06-20",
        ]
    )

    assert exit_code == 0
    metadata, _ = read_task(task_path)
    assert metadata["tags"] == ["api-work", "docs"]
    assert metadata["priority"] == "high"
    assert metadata["due"] == "2026-06-20"


def test_update_content_options_are_mutually_exclusive(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    write_task(tasks_dir, "000001-write-docs.md")
    source = tmp_path / "replacement.md"
    source.write_text("Replacement\n", encoding="utf-8")

    with pytest.raises(SystemExit) as error:
        main(["update", "write-docs", "--body", "New", "--file", str(source)])

    assert error.value.code == 2
    assert "not allowed with argument" in capsys.readouterr().err


def test_update_invalid_inputs_fail_clearly(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    write_task(tasks_dir, "000001-write-docs.md")

    with pytest.raises(SystemExit) as error:
        main(["update", "write-docs", "--tag", "!!!"])

    assert error.value.code == 2
    assert "Tags must contain at least one letter or number." in capsys.readouterr().err

    with pytest.raises(SystemExit) as error:
        main(["update", "write-docs", "--due", "2026-02-30"])

    assert error.value.code == 2
    assert "Invalid due date. Expected YYYY-MM-DD." in capsys.readouterr().err

    with pytest.raises(SystemExit) as error:
        main(["update", "write-docs", "--file", "missing.md"])

    assert error.value.code == 2
    assert "source file does not exist: missing.md" in capsys.readouterr().err


def test_update_accepts_path_and_explicit_id_references(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    tasks_dir = tmp_path / ".tasks"
    tasks_dir.mkdir()
    first_path = write_task(tasks_dir, "000001-first-task.md")
    second_path = write_task(tasks_dir, "000002-second-task.md")

    assert main(["update", str(first_path), "--title", "First by path"]) == 0
    assert main(["update", "task(000002)", "--title", "Second by id"]) == 0

    first_metadata, _ = read_task(first_path)
    second_metadata, _ = read_task(second_path)
    assert first_metadata["title"] == "First by path"
    assert second_metadata["title"] == "Second by id"
