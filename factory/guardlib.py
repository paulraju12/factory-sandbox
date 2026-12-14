"""Deterministic guards that run before any AI reviewer sees a branch.

Written for this repo's factory (not part of the upstream ZazenCodes factory).

- Scope: the spec's `## Files` section is the contract for which existing files
  the branch may change. A change outside it fails the gate.
- Risky paths: files named in policy.json `risky_paths` need a named human
  owner, even when the change is in scope and every test passes.
- Test weakening: removed assertions, `pytest.raises` or new skips in existing
  test files are flagged for the reviewers and the approver.
- Reviewer routing: policy.json decides which surfaces exist in this repo, and
  the reviewer eval (factory/evals/reviewer) sets the minimum model per reviewer.
"""

from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path

FACTORY = Path(__file__).resolve().parent
MODEL_ORDER = ["haiku", "sonnet", "opus"]  # cheapest first


def load_policy(factory: Path = FACTORY) -> dict:
    path = factory / "policy.json"
    return json.loads(path.read_text()) if path.exists() else {}


def _match(path: str, patterns) -> str | None:
    for p in patterns:
        if fnmatch.fnmatch(path, p):
            return p
    return None


def spec_files(spec_text: str) -> list[str] | None:
    """Backticked paths/globs listed under `## Files` in spec.md, or None if absent."""
    m = re.search(r"^## Files\s*$(.*?)(?=^## |\Z)", spec_text, re.MULTILINE | re.DOTALL)
    if not m:
        return None
    return re.findall(r"`([^`\s]+)`", m.group(1))


def parse_name_status(text: str) -> list[tuple[str, str]]:
    """`git diff --name-status` output → [(status letter, original path)]."""
    out = []
    for line in text.splitlines():
        if not line.strip():
            continue
        status, *paths = line.split("\t")
        out.append((status[0], paths[0]))
    return out


WEAKEN = re.compile(r"^-\s*(assert\b|with pytest\.raises)")
SKIP = re.compile(r"^\+.*(pytest\.mark\.skip|pytest\.skip\(|@pytest\.mark\.xfail)")


def weakened_tests(diff_text: str, test_globs) -> list[str]:
    """Lines in existing test files that remove an assertion or add a skip."""
    hits, current, new_file = [], None, False
    for line in diff_text.splitlines():
        if line.startswith("diff --git"):
            current = line.split(" b/", 1)[1]
            new_file = False
        elif line.startswith("new file mode"):
            new_file = True
        elif current and not new_file and _match(current, test_globs):
            if line.startswith(("---", "+++")):
                continue
            if WEAKEN.match(line) or SKIP.match(line):
                hits.append(f"{current}: {line[:100]}")
    return hits


def check_scope(changes, spec_text: str, policy: dict, diff_text: str = "") -> dict:
    """Decide PASS / FAIL / NEEDS-HUMAN for a branch's changes.

    changes: [(status, path)] from parse_name_status. New files (A) are always
    allowed; modified/deleted/renamed existing files must match `## Files`.
    """
    allowed = spec_files(spec_text)
    risky = policy.get("risky_paths", {})
    test_globs = policy.get("test_paths", ["tests/*"])
    out_of_scope, risky_hits = [], []
    for status, path in changes:
        if status != "A" and allowed is not None and not _match(path, allowed):
            out_of_scope.append(f"{status} {path}")
        owner_pattern = _match(path, risky)
        if owner_pattern:
            risky_hits.append(f"{path} (owner: {risky[owner_pattern]})")
    weak = weakened_tests(diff_text, test_globs)
    if out_of_scope:
        verdict = "FAIL"
    elif risky_hits:
        verdict = "NEEDS-HUMAN"
    else:
        verdict = "PASS"
    return {
        "verdict": verdict,
        "contract": allowed is not None,
        "allowed": allowed or [],
        "out_of_scope": out_of_scope,
        "risky": risky_hits,
        "weakened_tests": weak,
    }


def scope_report(result: dict) -> str:
    def section(title, items, empty):
        return f"## {title}\n" + ("\n".join(f"- {i}" for i in items) if items else empty) + "\n"

    contract = (
        "spec.md lists the files this job may change: " + ", ".join(result["allowed"])
        if result["contract"]
        else "spec.md has no `## Files` section, so scope was not enforced"
    )
    return (
        f"SCOPE: {result['verdict']}\n\n## Summary\n- {contract}\n"
        f"- {len(result['out_of_scope'])} file(s) changed outside the spec, "
        f"{len(result['risky'])} risky path(s), "
        f"{len(result['weakened_tests'])} weakened-test line(s)\n\n"
        + section("Out of scope", result["out_of_scope"], "None.")
        + "\n"
        + section("Risky paths (need the owner's approval)", result["risky"], "None.")
        + "\n"
        + section("Weakened tests (reviewers must justify each)", result["weakened_tests"], "None.")
    )


def eval_floor(reviewer: str, factory: Path = FACTORY) -> dict | None:
    """The cheapest model the reviewer eval says is good enough for this reviewer."""
    path = factory / "evals" / "reviewer" / "scores.json"
    if not path.exists():
        return None
    return json.loads(path.read_text()).get("recommended", {}).get(reviewer)


def stronger(a: str, b: str) -> str:
    ia = MODEL_ORDER.index(a) if a in MODEL_ORDER else -1
    ib = MODEL_ORDER.index(b) if b in MODEL_ORDER else -1
    return a if ia >= ib else b


def apply_policy(reviewers: dict, surfaces, policy: dict, factory: Path = FACTORY):
    """Drop reviewers for surfaces the repo doesn't have; raise models to the eval floor.

    Returns (reviewers, notes) where notes explain every change for the job log.
    """
    reviewers, notes = dict(reviewers), []
    repo_surfaces = policy.get("surfaces")
    surface_map = policy.get("_surface_reviewers", {})
    if repo_surfaces is not None:
        for surface in surfaces:
            if surface not in repo_surfaces:
                for r in surface_map.get(surface, []):
                    if reviewers.pop(r, None):
                        notes.append(f"skipped {r} reviewer: policy says this repo has no {surface}")
    if policy.get("reviewer_models") == "eval":
        for r, model in list(reviewers.items()):
            floor = eval_floor(r, factory)
            if floor and stronger(floor["model"], model) != model:
                reviewers[r] = floor["model"]
                notes.append(f"{r} reviewer {model} → {floor['model']}: eval {floor['evidence']}")
    return reviewers, notes
