"""Command line: python -m todo.cli add "Buy milk" | list | remove 1"""

import argparse
import sys
from pathlib import Path

from todo.store import TaskStore

DEFAULT_PATH = Path("tasks.json")


def main(argv=None, store=None) -> int:
    parser = argparse.ArgumentParser(prog="todo")
    sub = parser.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("title")
    sub.add_parser("list")
    r = sub.add_parser("remove")
    r.add_argument("id", type=int)
    args = parser.parse_args(argv)
    store = store or TaskStore(DEFAULT_PATH)

    if args.cmd == "add":
        t = store.add(args.title)
        print(f"added {t['id']}: {t['title']}")
    elif args.cmd == "list":
        for t in store.list():
            print(f"{t['id']}. {t['title']}")
    elif args.cmd == "remove":
        try:
            store.remove(args.id)
            print(f"removed {args.id}")
        except KeyError:
            print(f"no task {args.id}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
