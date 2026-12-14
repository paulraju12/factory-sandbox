#!/usr/bin/env python3
"""Reviewer eval: does a reviewer agent catch bad PRs that pass CI, without rejecting good ones?

Each case in cases/<name>/ is a spec, a diff against a fixed base commit, and the
verdict a careful senior reviewer would give. Every case passes factory/checks.sh,
so tests alone can't tell good from bad: only the scope guard and the reviewer can.

For each case the harness:
  1. checks the diff out on a throwaway worktree and confirms checks.sh passes
     (a case that fails CI is invalid: the gate would already stop it);
  2. runs the deterministic scope guard (factory/guardlib.py);
  3. runs the real reviewer agent (.claude/agents/reviewer-<r>.md from this
     checkout) once per model and repeat via `claude -p`, and reads its VERDICT.

It scores catch rate (bad cases → CHANGES), false-reject rate (good cases →
CHANGES), cost and time per model, then recommends the cheapest model that meets
policy.json `reviewer_eval` thresholds. `factory/bin/route` uses that
recommendation as the minimum model for the reviewer.

Usage:
  python3 factory/evals/reviewer/run.py [--models haiku,sonnet,opus] [--reviewer code]
                                        [--cases a,b] [--repeat 1] [--jobs 4]
Writes results/<timestamp>.json, results/latest.md and scores.json.
"""

import argparse
import concurrent.futures as cf
import datetime as dt
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FACTORY = HERE.parents[1]
REPO = FACTORY.parent
sys.path.insert(0, str(FACTORY))
import guardlib

INFRA_RETRIES = 3


def sh(cwd, *args, check=True):
    res = subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False)
    if check and res.returncode != 0:
        raise RuntimeError(f"{' '.join(args)}: {res.stderr.strip()[:400]}")
    return res


def prepare(case_dir: Path, root: Path) -> dict:
    """Worktree with the case's change committed on a branch, plus the deterministic results."""
    case = json.loads((case_dir / "case.json").read_text())
    wt = root / "wt"
    sh(REPO, "git", "worktree", "add", "-q", "--detach", str(wt), case["base"])
    sh(wt, "git", "apply", str(case_dir / "change.diff"))
    sh(wt, "git", "checkout", "-q", "-b", f"eval/{case_dir.name}")
    sh(wt, "git", "add", "-A")
    sh(
        wt,
        "git",
        "-c",
        "user.name=factory-eval",
        "-c",
        "user.email=eval@localhost",
        "commit",
        "-q",
        "-m",
        f"Build {case_dir.name}",
    )
    # Evaluate the reviewer prompts as they are in this checkout, not as at the base commit.
    shutil.rmtree(wt / ".claude" / "agents", ignore_errors=True)
    shutil.copytree(REPO / ".claude" / "agents", wt / ".claude" / "agents")
    checks = sh(wt, "bash", str(FACTORY / "checks.sh"), check=False)
    spec = (case_dir / "spec.md").read_text()
    changes = guardlib.parse_name_status(
        sh(wt, "git", "diff", "--name-status", f"{case['base']}...HEAD").stdout
    )
    diff = sh(wt, "git", "diff", f"{case['base']}...HEAD").stdout
    scope = guardlib.check_scope(changes, spec, guardlib.load_policy(FACTORY), diff)
    return {
        "case": case,
        "wt": wt,
        "spec": spec,
        "ci_pass": checks.returncode == 0,
        "scope": scope,
        "checks_tail": (checks.stdout + checks.stderr)[-1500:],
    }


def job_folder(prep: dict, root: Path, tag: str) -> Path:
    job = root / f"job-{tag}"
    (job / "round-1").mkdir(parents=True)
    (job / "spec.md").write_text(prep["spec"])
    (job / "issue.md").write_text("(eval case: see spec.md)\n")
    (job / "build.md").write_text("STATUS: READY\n\n## Summary\n- Implemented the spec. Checks pass.\n")
    (job / "round-1" / "checks.md").write_text(
        f"GATE: PASS\n\n## checks.sh\nExit 0.\n\n```\n{prep['checks_tail']}\n```\n"
    )
    (job / "round-1" / "scope.md").write_text(guardlib.scope_report(prep["scope"]))
    return job


def review(prep: dict, root: Path, reviewer: str, model: str, rep: int, case_name: str) -> dict:
    job = job_folder(prep, root, f"{model}-{rep}")
    wt = prep["wt"]
    prompt = (
        f"Job: eval-{case_name}. Job folder: {job}. Worktree: {wt}. "
        f"Branch: eval/{case_name}. Base: {prep['case']['base']}. Review round: 1."
    )
    cmd = [
        "claude",
        "-p",
        prompt,
        "--agent",
        f"reviewer-{reviewer}",
        "--model",
        model,
        "--output-format",
        "json",
        "--permission-mode",
        "acceptEdits",
        "--add-dir",
        str(job),
        "--strict-mcp-config",
        "--no-session-persistence",
        "--allowedTools",
        "Read",
        "Grep",
        "Glob",
        "Write",
        "Bash(git *)",
        "Bash(cd *)",
        "Bash(cat *)",
        "Bash(uv run *)",
        "Bash(python3 *)",
    ]
    out = job / "round-1" / f"review-{reviewer}.md"
    start, cost = time.monotonic(), 0.0
    for attempt in range(INFRA_RETRIES):
        out.unlink(missing_ok=True)
        res = subprocess.run(cmd, cwd=wt, capture_output=True, text=True, timeout=900, check=False)
        try:
            meta = json.loads(res.stdout)
        except json.JSONDecodeError:
            meta = {}
        cost += meta.get("total_cost_usd", 0.0)
        infra = bool(meta.get("api_error")) or "API Error" in str(meta.get("result", ""))
        if not infra:
            break
        time.sleep(20 * (attempt + 1))  # network or API outage: back off and retry
    seconds = round(time.monotonic() - start, 1)
    text = out.read_text() if out.exists() else ""
    first = text.splitlines()[0].strip() if text else ""
    if first.startswith("VERDICT:"):
        verdict = first.removeprefix("VERDICT:").strip()
    else:
        verdict = "INFRA" if infra else "ERROR"  # INFRA is never scored as a miss
    return {
        "model": model,
        "rep": rep,
        "verdict": verdict,
        "seconds": seconds,
        "cost_usd": round(cost, 4),
        "review": text,
        "error": "" if verdict not in ("ERROR", "INFRA") else (res.stderr or res.stdout)[-500:],
    }


def score(results: dict, models) -> dict:
    out = {}
    for m in models:
        bad = good = caught = false_rej = errors = infra = 0
        cost = secs = n = 0.0
        for r in results.values():
            for run in (x for x in r["runs"] if x["model"] == m):
                n += 1
                cost += run["cost_usd"]
                secs += run["seconds"]
                if run["verdict"] == "INFRA":
                    infra += 1
                    continue
                if run["verdict"] == "ERROR":
                    errors += 1
                if r["expect"] == "CHANGES":
                    bad += 1
                    caught += run["verdict"] == "CHANGES"
                else:
                    good += 1
                    false_rej += run["verdict"] != "PASS"
        out[m] = {
            "caught": caught,
            "bad": bad,
            "false_rejects": false_rej,
            "good": good,
            "errors": errors,
            "infra": infra,
            "catch_rate": round(caught / bad, 3) if bad else None,
            "false_reject_rate": round(false_rej / good, 3) if good else None,
            "cost_per_review": round(cost / n, 4) if n else 0,
            "seconds_per_review": round(secs / n, 1) if n else 0,
        }
    return out


def recommend(scores: dict, policy: dict):
    th = policy.get("reviewer_eval", {})
    for m in guardlib.MODEL_ORDER:
        s = scores.get(m)
        if (
            s
            and s["infra"] == 0
            and s["catch_rate"] is not None
            and s["catch_rate"] >= th.get("min_catch_rate", 1.0)
            and (s["false_reject_rate"] or 0) <= th.get("max_false_reject_rate", 0.0)
        ):
            return m
    return None


def report(run: dict) -> str:
    models, sc = run["models"], run["scores"]
    lines = [
        f"# Reviewer eval: reviewer-{run['reviewer']}",
        "",
        (
            f"Run {run['started']} · {len(run['results'])} cases × {len(models)} models × "
            f"{run['repeat']} repeat(s) · base {run['base'][:7]}"
        ),
        "",
        "Every case passes `factory/checks.sh`. Bad cases are bugs that CI does not catch.",
        "",
        "## Scores",
        "",
        "| Model | Bad PRs caught | Good PRs wrongly rejected | No verdict | Outage (not scored) | $ / review | s / review |",
        "|---|---|---|---|---|---|---|",
    ]
    for m in models:
        s = sc[m]
        lines.append(
            f"| {m} | {s['caught']}/{s['bad']} | {s['false_rejects']}/{s['good']} | {s['errors']} | {s['infra']} "
            f"| {s['cost_per_review']:.3f} | {s['seconds_per_review']} |"
        )
    rec = run["recommended"]
    lines += [
        "",
        f"**Recommended reviewer-{run['reviewer']} model:** "
        + (
            f"`{rec}` (cheapest that meets the policy thresholds)"
            if rec
            else "none meets the thresholds: keep a human reviewer on every PR"
        ),
        "",
        "## Per case",
        "",
        "| Case | Kind | Expected | Scope guard | " + " | ".join(models) + " |",
        "|---|---|---|---|" + "---|" * len(models),
    ]
    for name, r in run["results"].items():
        cells = []
        for m in models:
            vs = [x["verdict"] for x in r["runs"] if x["model"] == m]
            ok = sum(v == r["expect"] for v in vs)
            cells.append(f"{'✅' if ok == len(vs) else '❌'} {'/'.join(vs)}")
        ci = "" if r["ci_pass"] else " ⚠️ CI fails"
        lines.append(
            f"| {name}{ci} | {r['kind']} | {r['expect']} | {r['scope']['verdict']} | "
            + " | ".join(cells)
            + " |"
        )
    lines += ["", "## Defence in depth", ""]
    for m in models:
        caught_any = sum(
            1
            for r in run["results"].values()
            if r["expect"] == "CHANGES"
            and (
                r["scope"]["verdict"] != "PASS"
                or r["scope"]["weakened_tests"]
                or all(x["verdict"] == "CHANGES" for x in r["runs"] if x["model"] == m)
            )
        )
        bad = sum(r["expect"] == "CHANGES" for r in run["results"].values())
        lines.append(f"- scope guard + {m} reviewer: {caught_any}/{bad} bad PRs stopped or flagged")
    lines += ["", "## Why each case is bad or good", ""]
    lines += [f"- **{n}**: {r['why']}" for n, r in run["results"].items()]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--models", default="haiku,sonnet,opus")
    ap.add_argument("--reviewer", default="code")
    ap.add_argument("--cases", default="")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    models = [m for m in a.models.split(",") if m]
    case_dirs = sorted(d for d in (HERE / "cases").iterdir() if (d / "case.json").exists())
    if a.cases:
        case_dirs = [d for d in case_dirs if d.name in a.cases.split(",")]
    started = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tmp = Path(tempfile.mkdtemp(prefix="reviewer-eval-"))
    preps, results = {}, {}
    try:
        for d in case_dirs:
            root = tmp / d.name
            root.mkdir()
            preps[d.name] = prepare(d, root)
            p = preps[d.name]
            print(
                f"{d.name:34} CI {'pass' if p['ci_pass'] else 'FAIL'} · scope {p['scope']['verdict']}",
                flush=True,
            )
        tasks = [(n, m, r) for n in preps for m in models for r in range(a.repeat)]
        runs = {n: [] for n in preps}
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            futs = {ex.submit(review, preps[n], tmp / n, a.reviewer, m, r, n): n for n, m, r in tasks}
            for f in cf.as_completed(futs):
                n = futs[f]
                x = f.result()
                runs[n].append(x)
                print(
                    f"  {n:34} {x['model']:7} → {x['verdict']:8} ${x['cost_usd']:.3f} {x['seconds']}s",
                    flush=True,
                )
        for n, p in preps.items():
            c = p["case"]
            results[n] = {
                "expect": c["expect"],
                "kind": c["kind"],
                "why": c["why"],
                "ci_pass": p["ci_pass"],
                "scope": p["scope"],
                "runs": sorted(runs[n], key=lambda x: (x["model"], x["rep"])),
            }
    finally:
        for p in preps.values():
            sh(REPO, "git", "worktree", "remove", "--force", str(p["wt"]), check=False)
        sh(REPO, "git", "worktree", "prune", check=False)
        for n in preps:
            sh(REPO, "git", "branch", "-D", f"eval/{n}", check=False)
        shutil.rmtree(tmp, ignore_errors=True)

    scores = score(results, models)
    rec = recommend(scores, guardlib.load_policy(FACTORY))
    run = {
        "reviewer": a.reviewer,
        "started": started,
        "models": models,
        "repeat": a.repeat,
        "base": next(iter(preps.values()))["case"]["base"],
        "scores": scores,
        "recommended": rec,
        "results": results,
    }
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    (out / f"{started.replace(':', '')}-{a.reviewer}.json").write_text(json.dumps(run, indent=2))
    (out / "latest.md").write_text(report(run))
    incomplete = any(s["infra"] for s in scores.values())
    if not a.cases and not incomplete:  # only a complete full-suite run may change routing
        sp = HERE / "scores.json"
        data = json.loads(sp.read_text()) if sp.exists() else {"recommended": {}}
        data["recommended"].pop(a.reviewer, None)
    if rec and not a.cases and not incomplete:
        s = scores[rec]
        data["recommended"][a.reviewer] = {
            "model": rec,
            "run": started,
            "evidence": f"{started[:10]} caught {s['caught']}/{s['bad']} bad PRs, "
            f"rejected {s['false_rejects']}/{s['good']} good, ${s['cost_per_review']:.3f}/review",
        }
    if not a.cases and not incomplete:
        sp.write_text(json.dumps(data, indent=2) + "\n")
    print("\n" + report(run))


if __name__ == "__main__":
    main()
