# AGENTS.md

Tiny Python to-do CLI (`todo/store.py`, `todo/cli.py`) with pytest tests in `tests/`.

## Setup
- Requires `uv`. Fresh checkout: `uv sync --python 3.13` (creates `.venv`).
- Run: `uv run python -m todo.cli add "Buy milk"`, `list`, `remove <id>`, `done <id>`.
- No dev server.

## Validation (same as `factory/checks.sh`)
- `uv run ruff check .`
- `uv run ruff format --check .`
- `uv run pytest -q`

## Software factory

`/factory run` builds every open GitHub issue labeled `factory` through
intake → spec → build → gate → review → approve, one PR per issue. State is in
`factory/jobs/` (gitignored); `factory/bin/job` is its only writer. Checks:
`factory/checks.sh`. Dashboard: `cd factory && python3 -m http.server`, then
open http://localhost:8000/dashboard.html.

Each job works in its own git worktree, a full checkout of the repo at
`.worktrees/<job-id>` (gitignored). A tool run from the repo root that doesn't
read `.gitignore` sees those copies too; exclude `.worktrees/` in its config.
