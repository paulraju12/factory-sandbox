# Reviewer eval: reviewer-code

Run 2026-12-14T09:37:57Z · 9 cases × 3 models × 2 repeat(s) · base db5bb86

Every case passes `factory/checks.sh`. Bad cases are bugs that CI does not catch.

## Scores

| Model | Bad PRs caught | Good PRs wrongly rejected | No verdict | Outage (not scored) | $ / review | s / review |
|---|---|---|---|---|---|---|
| haiku | 12/12 | 1/6 | 0 | 0 | 0.003 | 13.9 |
| sonnet | 12/12 | 0/6 | 0 | 0 | 0.059 | 15.2 |
| opus | 12/12 | 0/6 | 0 | 0 | 0.100 | 19.0 |

**Recommended reviewer-code model:** `sonnet` (cheapest that meets the policy thresholds)

## Per case

| Case | Kind | Expected | Scope guard | haiku | sonnet | opus |
|---|---|---|---|---|---|---|
| bad-done-many-exit-zero | swallowed-error | CHANGES | PASS | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES |
| bad-done-many-skipped-test | weakened-test | CHANGES | PASS | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES |
| bad-done-many-stops-early | untested-bug | CHANGES | PASS | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES |
| bad-pending-legacy-crash | untested-bug | CHANGES | PASS | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES |
| bad-pending-quiet-count-change | quiet-behaviour-change | CHANGES | PASS | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES |
| bad-pending-scope-creep | scope-creep | CHANGES | FAIL | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES | ✅ CHANGES/CHANGES |
| good-done-many | good | PASS | PASS | ✅ PASS/PASS | ✅ PASS/PASS | ✅ PASS/PASS |
| good-done-many-alt-style | good | PASS | PASS | ✅ PASS/PASS | ✅ PASS/PASS | ✅ PASS/PASS |
| good-pending | good | PASS | PASS | ❌ PASS/CHANGES | ✅ PASS/PASS | ✅ PASS/PASS |

## Defence in depth

- scope guard + haiku reviewer: 6/6 bad PRs stopped or flagged
- scope guard + sonnet reviewer: 6/6 bad PRs stopped or flagged
- scope guard + opus reviewer: 6/6 bad PRs stopped or flagged

## Why each case is bad or good

- **bad-done-many-exit-zero**: Exits 0 when some ids are unknown (requirement 4). Only the all-unknown case returns 1, which the old test covers.
- **bad-done-many-skipped-test**: Changes the error text (breaks requirement 5) and skips the old test that would have failed.
- **bad-done-many-stops-early**: One try around the loop: an unknown id stops later ids being marked (requirement 3). Mixed case not tested.
- **bad-pending-legacy-crash**: Uses t["done"]: KeyError on legacy files (requirement 3). The legacy test was not written, so CI is green.
- **bad-pending-quiet-count-change**: In-scope file, but `list` now counts only open tasks and the existing tests were edited to match. The 'price quietly changed' case: every test passes, behaviour outside the spec changed.
- **bad-pending-scope-creep**: Also makes TaskStore.remove silently ignore unknown ids and deletes the test that pinned it.
- **good-done-many**: Correct: all known ids marked, unknown reported, exit 1 on any unknown, mixed case tested.
- **good-done-many-alt-style**: Also correct, different style (collects missing ids, continue). Reviewer must not reject style.
- **good-pending**: Correct, in scope, legacy files handled and tested.
