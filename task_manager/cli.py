from __future__ import annotations

import argparse
from pathlib import Path

from task_manager.documents import TaskDocument, create_manual_task


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="task")
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="add a task")
    add_parser.add_argument("title")
    add_parser.set_defaults(handler=handle_add)

    return parser


def handle_add(args: argparse.Namespace) -> int:
    path = create_manual_task(Path.cwd(), TaskDocument(title=args.title))
    print(path)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
