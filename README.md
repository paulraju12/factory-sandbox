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

## What I built on top (my code)

The base pipeline above is open source. After running it I found two gaps and built
the layer below myself. Everything in this section is mine:

| Part | Files | What it does |
|---|---|---|
| Scope guard (no AI) | `factory/guardlib.py`, `factory/bin/scope`, hook in `factory/bin/gate` | The spec now has a `## Files` contract. The gate **fails** a branch that changes an existing file outside it, sends risky paths (`policy.json`) to a named human owner, and flags removed assertions / added skips in existing tests. |
| Per-repo policy | `factory/policy.json`, hook in `factory/bin/route` | Says which surfaces a repo really has (this CLI has no UI, so UX/UI reviewers no longer run), which paths are risky and who owns them. |
| Reviewer eval | `factory/evals/reviewer/` | 9 pull requests that **all pass CI**: 3 good, 6 bad (untested bug, swallowed error, weakened test, scope creep, and a *quiet behaviour change in an in-scope file*: the "price changed but tests pass" case). Runs the real `reviewer-code` agent on every case per model, and scores catch rate, false rejects, cost and time. |
| Label check | `factory/evals/reviewer/verify_labels.py`, `hidden_tests.py` | Proves the eval itself is right: each bad case fails a hidden test, each good case passes all of them. |
| Eval-driven routing | `guardlib.apply_policy`, `scores.json` | The cheapest model that meets the policy thresholds (catch 100%, 0 false rejects) becomes the **minimum** model for that reviewer. A new model or prompt only goes live if it scores at least as well. |
| Run stats | `factory/bin/stats` | Cost, time, rounds and first-pass rate across jobs. |
| Tests | `tests/test_factory_guard.py` | Unit tests for the guard and routing, run by `checks.sh`. |

Results of the latest eval run: [`factory/evals/reviewer/results/latest.md`](factory/evals/reviewer/results/latest.md).

### Latest results (9 cases × 3 models × 2 repeats = 54 real reviews)

| Model | Bad PRs caught | Good PRs wrongly rejected | $ / review |
|---|---|---|---|
| haiku | 12/12 | **1/6** | 0.003 |
| sonnet | 12/12 | 0/6 | 0.059 |
| opus | 12/12 | 0/6 | 0.100 |

- Every model caught every bad PR, including the quiet behaviour change with edited tests.
- Haiku blocked a correct PR once (1 of 2 runs) over a missing docstring line: a style nit the prompt says
  must not block. A reviewer that blocks good code causes extra build rounds, so it fails the policy.
- So routing picks **sonnet** for the code reviewer: the cheapest model with 100% catch and 0 false rejects.
  It also drops the UX/UI reviewers here (no UI), so a low-risk job runs 1 reviewer instead of 3.
- The scope guard alone failed the scope-creep PR and flagged the weakened tests, with no AI involved.
- The first run hit a network outage; the harness now retries outages and never scores them as misses,
  and an incomplete run can't change routing.

```
python3 factory/evals/reviewer/verify_labels.py              # are the labels right?
python3 factory/evals/reviewer/run.py --models haiku,sonnet,opus --repeat 2
factory/bin/stats                                            # run log
```

### How it learns
1. A bad PR that got through (or a good one that was blocked) becomes a new case in `factory/evals/reviewer/cases/`.
2. Any change to a reviewer prompt in `.claude/agents/` or to the model is re-scored on every case.
3. `scores.json` moves routing only when the new setup scores at least as well, and that's the factory's regression test for itself.

## Still to do for a real team
- Store job records centrally (cost, time, rounds, outcome) with spend limits and a kill switch, instead of on one laptop.
- Run the reviewer eval in CI on every change to `.claude/agents/**` or `factory/policy.json`.
- Provider-neutral reviewer runner, so other models can be scored on the same cases.

## The app
```
uv run python -m todo.cli add "Buy milk"
uv run python -m todo.cli done 1
uv run python -m todo.cli list
```
