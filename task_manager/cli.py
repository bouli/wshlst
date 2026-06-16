from __future__ import annotations

import argparse
from pathlib import Path

from task_manager.documents import (
    VALID_PRIORITIES,
    TaskDocument,
    TaskMetadataError,
    TaskSource,
    create_manual_task,
    normalize_tags,
    validate_due,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="task")
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="add a task")
    add_parser.add_argument("title")
    source_group = add_parser.add_mutually_exclusive_group()
    source_group.add_argument("--file", type=Path, help="copy markdown content from a file")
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


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
