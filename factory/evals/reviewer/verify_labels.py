#!/usr/bin/env python3
"""Check the eval's own labels before trusting its scores.

For every case: apply the diff on a throwaway worktree, confirm the repo's
checks pass (so CI can't tell good from bad), then run hidden_tests.py. A PASS
case must pass every hidden test; a CHANGES case must fail at least one.
Usage: python3 factory/evals/reviewer/verify_labels.py
"""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]


def sh(cwd, *args):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False)


def main():
    bad_labels = 0
    for d in sorted(p for p in (HERE / "cases").iterdir() if (p / "case.json").exists()):
        case = json.loads((d / "case.json").read_text())
        tmp = Path(tempfile.mkdtemp(prefix="label-"))
        wt = tmp / "wt"
        try:
            sh(REPO, "git", "worktree", "add", "-q", "--detach", str(wt), case["base"])
            sh(wt, "git", "apply", str(d / "change.diff"))
            ci = sh(wt, "bash", "factory/checks.sh").returncode == 0
            shutil.copy(HERE / "hidden_tests.py", wt / "hidden_tests.py")
            hidden = sh(
                wt, "uv", "run", "--quiet", "pytest", "-q", "-p", "no:cacheprovider", "hidden_tests.py"
            )
            failed = [
                ln.split("::")[1].split(" ")[0]
                for ln in hidden.stdout.splitlines()
                if ln.startswith("FAILED")
            ]
            ok = ci and ((case["expect"] == "PASS") == (not failed))
            bad_labels += not ok
            print(
                f"{'ok ' if ok else 'BAD'} {d.name:34} expect {case['expect']:7} CI {'pass' if ci else 'FAIL'} "
                f"hidden failures: {', '.join(failed) or 'none'}"
            )
        finally:
            sh(REPO, "git", "worktree", "remove", "--force", str(wt))
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{'All labels verified.' if not bad_labels else f'{bad_labels} case label(s) wrong.'}")
    sys.exit(1 if bad_labels else 0)


if __name__ == "__main__":
    main()
