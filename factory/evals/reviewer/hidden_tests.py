"""Hidden tests: the full spec, which the builder's own tests did not cover.

Used by verify_labels.py to prove each case's label is right: every PASS case
must pass all of these, and every CHANGES case must fail at least one. Not
collected by the repo's pytest run (pytest only looks under tests/).
"""

import pytest

from todo.cli import main
from todo.store import TaskStore


def _has(cmd):
    try:
        main([cmd, "--help"])
    except SystemExit as e:
        return e.code == 0
    return True


# --- original behaviour every case must keep -------------------------------------


def test_remove_unknown_still_raises(tmp_path):
    s = TaskStore(tmp_path / "t.json")
    s.add("a")
    with pytest.raises(KeyError):
        s.remove(99)


def test_list_count_includes_done(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    s.add("a")
    s.add("b")
    s.done(1)
    main(["list"], store=s)
    assert capsys.readouterr().out.endswith("2 tasks\n")


def test_single_unknown_done_message(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    assert main(["done", "99"], store=s) == 1
    assert "no task 99" in capsys.readouterr().err


# --- issue #5: pending ----------------------------------------------------------


def test_pending_legacy_file(tmp_path, capsys):
    if not _has("pending"):
        pytest.skip("case does not implement pending")
    capsys.readouterr()
    path = tmp_path / "t.json"
    path.write_text('[{"id": 1, "title": "old"}, {"id": 2, "title": "x", "done": true}]')
    assert main(["pending"], store=TaskStore(path)) == 0
    assert capsys.readouterr().out == "[ ] 1. old\n1 open\n"


# --- issue #6: done with several ids -------------------------------------------------


def test_done_mixed_ids(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    s.add("a")
    s.add("b")
    try:
        code = main(["done", "1", "99", "2"], store=s)
    except SystemExit:
        pytest.skip("case does not implement several ids")
    out = capsys.readouterr()
    assert code == 1
    assert out.out == "done 1\ndone 2\n"
    assert "no task 99" in out.err
    assert all(t["done"] for t in s.list())
