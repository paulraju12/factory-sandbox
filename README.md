# factory-sandbox

A small test project I used to try a **software factory**: AI agents in Claude Code that take a GitHub issue and turn it into a reviewed, tested, merged pull request.

The factory is the open-source ZazenCodes "Software Factory v2", installed and adapted for this repo (`.claude/agents/`, `.claude/skills/factory/`, `factory/`).

## The flow

```
GitHub issue (label: factory)
  → Intake      decide if it's worth building, scope it, rate the risk (low / medium / high)
  → Spec        write what to build and the acceptance criteria
  → Build       code + tests in an isolated git worktree
  → Gate        factory/checks.sh: lint, format, tests, compile (no AI, deterministic)
  → Review      code, UX and UI reviewers in parallel (security review for higher-risk jobs);
                any FAIL sends the job back to Build with the feedback
  → Approve     merge automatically, or label the issue factory:needs-human
  → Merged PR
```

Job state lives in `factory/jobs/<id>/job.json` and is only changed by `factory/bin/job`, so runs are resumable and auditable.

## What I tested

| Issue | Result |
|---|---|
| [#1 Add a `done` command](https://github.com/paulraju12/factory-sandbox/issues/1) | Accepted (low risk) → built → gate passed → code/UX/UI reviews passed → approved → [PR #3](https://github.com/paulraju12/factory-sandbox/pull/3) merged |
| [#2 Show the number of tasks in `list`](https://github.com/paulraju12/factory-sandbox/issues/2) | Same path → [PR #4](https://github.com/paulraju12/factory-sandbox/pull/4) merged |

The factory also wrote the tests for both features (4 → 14 tests).

## What I'd change for a real team
- Pick reviewers per repo: intake marked this CLI as having a UI, so UI/UX reviewers ran where there are no screens.
- Choose reviewer models from evals, not price: a weak reviewer either passes bad code or causes costly retry loops.
- Store job records centrally (cost, time, rounds, outcome) with spend limits and a kill switch, instead of on one laptop.

## The app
```
uv run python -m todo.cli add "Buy milk"
uv run python -m todo.cli done 1
uv run python -m todo.cli list
```
