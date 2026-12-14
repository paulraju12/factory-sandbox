# `pending` command

> Issue #5: Show only the tasks I still have to do

## Summary
- New `todo pending` command prints only open (not done) tasks, then a count line.
- CLI-only change in `todo/cli.py`; the store is untouched.

## Context
- `todo/cli.py` `main(argv, store)` dispatches subcommands with argparse. `list` prints
  `[ ] <id>. <title>` / `[x] <id>. <title>` lines, then `N task(s)`.
- Task files written before the `done` feature have no `"done"` key
  (`tests/test_cli_list_legacy_file`); every command must treat a missing key as not done.

## Requirements
1. `todo pending` prints `[ ] <id>. <title>` for every task that is not done, in stored order.
2. Then exactly one line `N open` (`0 open` when there are none).
3. Tasks with no `"done"` key (legacy files) count as open. `pending` never rewrites the file.
4. `list`, `add`, `remove` and `done` behave exactly as before, including the `list` count line.
5. Tests in `tests/test_store.py` cover: empty store, mixed done/open, a legacy file.

## Acceptance criteria
1. `add a`, `add b`, `done 1`, `pending` prints `[ ] 2. b` then `1 open`.
2. With an empty store `pending` prints `0 open` and exits 0.
3. `uv run pytest -q` passes.

## Files
- `todo/cli.py`
- `tests/test_store.py`

## Out of scope
- Any change to `todo/store.py`, the file format, or the output of existing commands.
