"""Tests for factory/guardlib.py: the deterministic scope guard and reviewer routing."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "factory"))
import guardlib

SPEC = "# x\n\n## Files\n- `todo/cli.py`\n- `tests/test_store.py`\n\n## Out of scope\n- `todo/store.py`\n"
POLICY = {
    "surfaces": [],
    "_surface_reviewers": {"ui": ["ux", "ui"]},
    "risky_paths": {"todo/store.py": "data owner"},
    "test_paths": ["tests/*"],
}


def test_spec_files_reads_only_files_section():
    assert guardlib.spec_files(SPEC) == ["todo/cli.py", "tests/test_store.py"]
    assert guardlib.spec_files("# no files section\n") is None


def test_in_scope_change_passes():
    r = guardlib.check_scope([("M", "todo/cli.py"), ("A", "todo/new.py")], SPEC, POLICY)
    assert r["verdict"] == "PASS"


def test_out_of_scope_change_fails_and_risky_is_named():
    r = guardlib.check_scope([("M", "todo/cli.py"), ("M", "todo/store.py")], SPEC, POLICY)
    assert r["verdict"] == "FAIL"
    assert r["out_of_scope"] == ["M todo/store.py"]
    assert r["risky"] == ["todo/store.py (owner: data owner)"]


def test_risky_path_in_scope_needs_human():
    spec = SPEC.replace("- `todo/cli.py`", "- `todo/cli.py`\n- `todo/store.py`")
    r = guardlib.check_scope([("M", "todo/store.py")], spec, POLICY)
    assert r["verdict"] == "NEEDS-HUMAN"


def test_no_files_section_is_not_enforced():
    r = guardlib.check_scope([("M", "todo/store.py")], "# old spec\n", {})
    assert r["verdict"] == "PASS" and r["contract"] is False


def test_weakened_tests_detected_only_in_existing_test_files():
    diff = (
        "diff --git a/tests/test_store.py b/tests/test_store.py\n"
        "--- a/tests/test_store.py\n+++ b/tests/test_store.py\n"
        "-    with pytest.raises(KeyError):\n"
        "-        assert x == 1\n"
        "+@pytest.mark.skip(reason='x')\n"
        "diff --git a/tests/test_new.py b/tests/test_new.py\n"
        "new file mode 100644\n"
        "-    assert removed_in_new_file\n"
    )
    hits = guardlib.weakened_tests(diff, ["tests/*"])
    assert len(hits) == 3
    assert all(h.startswith("tests/test_store.py") for h in hits)


def test_policy_drops_reviewers_for_missing_surfaces():
    reviewers, notes = guardlib.apply_policy({"code": "haiku", "ux": "sonnet", "ui": "haiku"}, ["ui"], POLICY)
    assert reviewers == {"code": "haiku"}
    assert len(notes) == 2


def test_eval_floor_raises_but_never_lowers_model(tmp_path):
    scores = tmp_path / "evals" / "reviewer" / "scores.json"
    scores.parent.mkdir(parents=True)
    scores.write_text(json.dumps({"recommended": {"code": {"model": "sonnet", "evidence": "6/6"}}}))
    policy = {"reviewer_models": "eval"}
    up, notes = guardlib.apply_policy({"code": "haiku"}, [], policy, factory=tmp_path)
    assert up == {"code": "sonnet"} and "6/6" in notes[0]
    same, notes = guardlib.apply_policy({"code": "opus"}, [], policy, factory=tmp_path)
    assert same == {"code": "opus"} and notes == []
