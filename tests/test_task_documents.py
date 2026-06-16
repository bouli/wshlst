from __future__ import annotations

import pytest

from task_manager.documents import (
    TaskMetadataError,
    decode_task_markdown,
    encode_task_markdown,
    format_task_path,
    normalize_tags,
    next_task_id,
    read_task,
    slugify,
    task_metadata,
    validate_due,
    validate_metadata,
    validate_priority,
    validate_status,
)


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


def test_task_metadata_includes_full_v1_model():
    metadata = task_metadata(
        "Write docs",
        task_id="000001",
        tags=["Docs", "api work"],
        priority="high",
        due="2026-06-16",
        timestamp="2026-06-16T12:00:00Z",
    )

    assert metadata == {
        "id": "000001",
        "title": "Write docs",
        "status": "todo",
        "source": {"type": "manual", "value": None},
        "created_at": "2026-06-16T12:00:00Z",
        "updated_at": "2026-06-16T12:00:00Z",
        "finished_at": None,
        "priority": "high",
        "tags": ["docs", "api-work"],
        "due": "2026-06-16",
    }


@pytest.mark.parametrize("status", ["todo", "done", "archived"])
def test_validate_status_accepts_supported_values(status):
    assert validate_status(status) == status


def test_validate_status_rejects_unknown_values():
    with pytest.raises(TaskMetadataError, match="Invalid status"):
        validate_status("blocked")


@pytest.mark.parametrize("priority", ["low", "normal", "high"])
def test_validate_priority_accepts_supported_values(priority):
    assert validate_priority(priority) == priority


def test_validate_priority_rejects_unknown_values():
    with pytest.raises(TaskMetadataError, match="Invalid priority"):
        validate_priority("urgent")


def test_validate_due_accepts_iso_date_only():
    assert validate_due("2026-06-16") == "2026-06-16"
    assert validate_due(None) is None


@pytest.mark.parametrize("due", ["2026-6-16", "2026-02-30", "2026-06-16T12:00:00Z"])
def test_validate_due_rejects_invalid_dates(due):
    with pytest.raises(TaskMetadataError, match="Invalid due date"):
        validate_due(due)


def test_normalize_tags_lowercases_slugifies_and_deduplicates():
    assert normalize_tags([" API Work ", "Docs", "api-work"]) == ["api-work", "docs"]


def test_normalize_tags_rejects_empty_slug_values():
    with pytest.raises(TaskMetadataError, match="Tags must contain"):
        normalize_tags(["!!!"])


def test_validate_metadata_requires_normalized_tags():
    metadata = task_metadata("Write docs", task_id="000001")
    metadata["tags"] = ["Docs"]

    with pytest.raises(TaskMetadataError, match="normalized"):
        validate_metadata(metadata)


def test_frontmatter_round_trip_preserves_body_and_validates_metadata():
    metadata = task_metadata(
        "Write docs",
        task_id="000001",
        tags=["docs"],
        priority="low",
        due="2026-06-16",
        timestamp="2026-06-16T12:00:00Z",
    )
    body = "# Notes\n\nKeep this body.\n---\nEven with delimiters.\n"

    encoded = encode_task_markdown(metadata, body)
    decoded_metadata, decoded_body = decode_task_markdown(encoded)

    assert decoded_metadata == metadata
    assert decoded_body == f"\n\n{body}"


def test_read_task_repairs_missing_metadata_and_preserves_body(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "task_manager.documents.utc_now_iso", lambda: "2026-06-16T13:00:00Z"
    )
    path = tmp_path / "000042-repair-me.md"
    original_body = "\n\n# Keep\n\nBody text.\n---\nDo not touch.\n"
    path.write_text(
        "---\ntitle: Repair me\nstatus: todo\n---" + original_body,
        encoding="utf-8",
    )

    task = read_task(path)

    assert task.metadata["id"] == "000042"
    assert task.metadata["title"] == "Repair me"
    assert task.metadata["created_at"] == "2026-06-16T13:00:00Z"
    assert task.metadata["updated_at"] == "2026-06-16T13:00:00Z"
    assert task.metadata["source"] == {"type": "manual", "value": None}
    assert task.metadata["tags"] == []
    assert task.metadata["priority"] == "normal"
    assert task.metadata["due"] is None
    assert task.body == original_body
    assert path.read_text(encoding="utf-8").split("---", 2)[2] == original_body


def test_read_task_repairs_missing_frontmatter_as_manual_task(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "task_manager.documents.utc_now_iso", lambda: "2026-06-16T13:00:00Z"
    )
    path = tmp_path / "000007-existing-note.md"
    original_body = "# Existing note\n\n- keep this\n"
    path.write_text(original_body, encoding="utf-8")

    task = read_task(path)

    assert task.metadata["id"] == "000007"
    assert task.metadata["title"] == "existing note"
    assert task.body == f"\n\n{original_body}"
    assert path.read_text(encoding="utf-8").endswith(f"\n\n{original_body}")


def test_read_task_rejects_unrecoverable_malformed_frontmatter(tmp_path):
    path = tmp_path / "000001-bad.md"
    path.write_text("---\ntitle: [broken\n---\nBody\n", encoding="utf-8")

    with pytest.raises(TaskMetadataError, match="malformed YAML frontmatter"):
        read_task(path)
