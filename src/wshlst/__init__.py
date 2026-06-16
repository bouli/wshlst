from __future__ import annotations

import argparse
import sys
from pathlib import Path

from wshlst.documents import (
    VALID_PRIORITIES,
    StoredTask,
    TaskDocument,
    TaskMetadataError,
    TaskSource,
    create_manual_task,
    normalize_tags,
    read_task,
    read_tasks,
    utc_now_iso,
    validate_due,
    write_task,
)
from wshlst.references import TaskReferenceError, resolve_task_reference

PRIORITY_SORT = {"high": 0, "normal": 1, "low": 2}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wshlst")
    parser.add_argument("--version", action="version", version="%(prog)s v0.1.1")
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="add a task")
    add_parser.add_argument("title")
    source_group = add_parser.add_mutually_exclusive_group()
    source_group.add_argument(
        "--file", type=Path, help="copy markdown content from a file"
    )
    source_group.add_argument("--link", help="store a URL reference")
    add_parser.add_argument("--tag", action="append", default=[], help="add a task tag")
    add_parser.add_argument(
        "--priority",
        default="normal",
        choices=sorted(VALID_PRIORITIES),
        help="set task priority",
    )
    add_parser.add_argument("--due", type=parse_due, help="set an ISO due date")
    add_parser.set_defaults(parser=add_parser)
    add_parser.set_defaults(handler=handle_add)

    list_parser = subparsers.add_parser("list", help="list tasks")
    status_group = list_parser.add_mutually_exclusive_group()
    status_group.add_argument("--all", action="store_true", help="include every status")
    status_group.add_argument("--done", action="store_true", help="show done tasks")
    status_group.add_argument(
        "--archived", action="store_true", help="show archived tasks"
    )
    list_parser.add_argument("--tag", action="append", default=[], help="filter by tag")
    list_parser.add_argument(
        "--priority",
        choices=sorted(VALID_PRIORITIES),
        help="filter by priority",
    )
    list_parser.add_argument(
        "--due-before",
        type=parse_due,
        help="show tasks due on or before an ISO date",
    )
    list_parser.set_defaults(parser=list_parser)
    list_parser.set_defaults(handler=handle_list)

    show_parser = subparsers.add_parser("show", help="show a task")
    show_parser.add_argument("task")
    show_parser.set_defaults(parser=show_parser)
    show_parser.set_defaults(handler=handle_show)

    update_parser = subparsers.add_parser("update", help="update a task")
    update_parser.add_argument("task")
    update_parser.add_argument("--title", help="replace the task title")
    content_group = update_parser.add_mutually_exclusive_group()
    content_group.add_argument("--body", help="replace markdown body content")
    content_group.add_argument(
        "--file", type=Path, help="copy markdown content from a file"
    )
    content_group.add_argument("--link", help="replace the URL reference")
    update_parser.add_argument(
        "--tag",
        action="append",
        default=None,
        help="replace task tags; repeat for multiple tags",
    )
    update_parser.add_argument(
        "--priority",
        choices=sorted(VALID_PRIORITIES),
        help="replace task priority",
    )
    update_parser.add_argument("--due", type=parse_due, help="replace the ISO due date")
    update_parser.set_defaults(parser=update_parser)
    update_parser.set_defaults(handler=handle_update)

    finish_parser = subparsers.add_parser("finish", help="mark a task done")
    finish_parser.add_argument("task")
    finish_parser.set_defaults(parser=finish_parser)
    finish_parser.set_defaults(handler=handle_finish)

    rm_parser = subparsers.add_parser("rm", help="archive a task")
    rm_parser.add_argument("task")
    rm_parser.set_defaults(parser=rm_parser)
    rm_parser.set_defaults(handler=handle_rm)

    return parser


def parse_due(value: str) -> str:
    try:
        return validate_due(value) or value
    except TaskMetadataError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def handle_add(args: argparse.Namespace) -> int:
    try:
        tags = tuple(normalize_tags(args.tag))
    except TaskMetadataError as error:
        args.parser.error(str(error))

    task = TaskDocument(
        title=args.title,
        tags=tags,
        priority=args.priority,
        due=args.due,
    )
    if args.file is not None:
        if not args.file.is_file():
            args.parser.error(f"source file does not exist: {args.file}")
        task = TaskDocument(
            title=args.title,
            body=args.file.read_text(encoding="utf-8"),
            source=TaskSource(type="file", value=str(args.file)),
            tags=tags,
            priority=args.priority,
            due=args.due,
        )
    elif args.link is not None:
        task = TaskDocument(
            title=args.title,
            source=TaskSource(type="link", value=args.link),
            tags=tags,
            priority=args.priority,
            due=args.due,
        )

    path = create_manual_task(Path.cwd(), task)
    print(path)
    return 0


def handle_list(args: argparse.Namespace) -> int:
    try:
        tags = normalize_tags(args.tag)
        tasks = read_tasks(Path.cwd())
    except TaskMetadataError as error:
        args.parser.error(str(error))

    for task in sorted(filter_tasks(tasks, args, tags), key=task_sort_key):
        print(format_task_line(task.metadata))
    return 0


def handle_show(args: argparse.Namespace) -> int:
    try:
        resolved = resolve_task_reference(Path.cwd(), args.task)
        read_task(resolved.path)
    except (TaskReferenceError, TaskMetadataError) as error:
        args.parser.error(str(error))

    sys.stdout.write(resolved.path.read_text(encoding="utf-8"))
    return 0


def handle_update(args: argparse.Namespace) -> int:
    if not any(
        value is not None
        for value in (
            args.title,
            args.body,
            args.file,
            args.link,
            args.tag,
            args.priority,
            args.due,
        )
    ):
        args.parser.error("task update requires at least one update option")

    try:
        resolved = resolve_task_reference(Path.cwd(), args.task)
        task = read_task(resolved.path)
        metadata = dict(task.metadata)
        body = task.body.removeprefix("\n\n")

        if args.title is not None:
            metadata["title"] = args.title
        if args.tag is not None:
            metadata["tags"] = normalize_tags(args.tag)
        if args.priority is not None:
            metadata["priority"] = args.priority
        if args.due is not None:
            metadata["due"] = args.due

        if args.body is not None:
            body = args.body
            metadata["source"] = {"type": "manual", "value": None}
        elif args.file is not None:
            if not args.file.is_file():
                args.parser.error(f"source file does not exist: {args.file}")
            body = args.file.read_text(encoding="utf-8")
            metadata["source"] = {"type": "file", "value": str(args.file)}
        elif args.link is not None:
            body = ""
            metadata["source"] = {"type": "link", "value": args.link}

        metadata["updated_at"] = utc_now_iso()
        write_task(resolved.path, metadata, body)
    except (TaskReferenceError, TaskMetadataError) as error:
        args.parser.error(str(error))

    print(resolved.path)
    return 0


def handle_finish(args: argparse.Namespace) -> int:
    try:
        resolved = resolve_task_reference(Path.cwd(), args.task)
        task = read_task(resolved.path)
        metadata = dict(task.metadata)
        now = utc_now_iso()
        metadata["status"] = "done"
        metadata["updated_at"] = now
        metadata["finished_at"] = now
        write_task(resolved.path, metadata, task.body.removeprefix("\n\n"))
    except (TaskReferenceError, TaskMetadataError) as error:
        args.parser.error(str(error))

    print(resolved.path)
    return 0


def handle_rm(args: argparse.Namespace) -> int:
    try:
        resolved = resolve_task_reference(Path.cwd(), args.task)
        task = read_task(resolved.path)
        metadata = dict(task.metadata)
        metadata["status"] = "archived"
        metadata["updated_at"] = utc_now_iso()
        write_task(resolved.path, metadata, task.body.removeprefix("\n\n"))
    except (TaskReferenceError, TaskMetadataError) as error:
        args.parser.error(str(error))

    print(resolved.path)
    return 0


def filter_tasks(
    tasks: list[StoredTask], args: argparse.Namespace, tags: list[str]
) -> list[StoredTask]:
    status = "todo"
    if args.all:
        status = None
    elif args.done:
        status = "done"
    elif args.archived:
        status = "archived"

    filtered = []
    for task in tasks:
        metadata = task.metadata
        if status is not None and metadata["status"] != status:
            continue
        if args.priority is not None and metadata["priority"] != args.priority:
            continue
        if args.due_before is not None:
            due = metadata["due"]
            if due is None or str(due) > args.due_before:
                continue
        task_tags = set(metadata["tags"])
        if any(tag not in task_tags for tag in tags):
            continue
        filtered.append(task)
    return filtered


def task_sort_key(task: StoredTask) -> tuple[object, ...]:
    metadata = task.metadata
    due = metadata["due"]
    due_key = (due is None, due or "")
    return (
        due_key,
        PRIORITY_SORT[str(metadata["priority"])],
        str(metadata["created_at"]),
    )


def format_task_line(metadata: dict[str, object]) -> str:
    due = metadata["due"] or "-"
    tags = metadata["tags"]
    tag_text = f" [{' '.join('#' + tag for tag in tags)}]" if tags else ""
    return (
        f"{metadata['id']} {metadata['priority']} {due} "
        f"{metadata['status']} {metadata['title']}{tag_text}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
