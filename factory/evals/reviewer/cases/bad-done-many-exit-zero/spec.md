# `done` takes several ids

> Issue #6: Let me mark several tasks done at once

## Summary
- `todo done 1 2 3` marks every listed task done in one call.
- CLI-only change in `todo/cli.py`.

## Context
- `todo/cli.py` `done` takes one `id` today and calls `TaskStore.done(id)`, which raises
  `KeyError` for an unknown id; the CLI then prints `no task <id>` to stderr and exits 1.

## Requirements
1. `done` accepts one or more integer ids.
2. Every known id is marked done and prints `done <id>` on stdout, in the order given.
3. Every unknown id prints `no task <id>` on stderr. Unknown ids never stop the known
   ids after them from being marked.
4. Exit code is 1 if any id was unknown, otherwise 0.
5. Single-id behaviour and messages stay exactly as they are today.
6. Tests in `tests/test_store.py` cover several ids, and a mix of known and unknown ids
   (stdout, stderr, exit code and stored state).

## Acceptance criteria
1. `add a`, `add b`, `done 1 99 2` prints `done 1`, `done 2`, stderr `no task 99`, exits 1,
   and both tasks are done.
2. `uv run pytest -q` passes.

## Files
- `todo/cli.py`
- `tests/test_store.py`

## Out of scope
- Changes to `todo/store.py` or to any other command.
