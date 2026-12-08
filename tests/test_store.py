import pytest

from todo.cli import main
from todo.store import TaskStore


def test_add_and_list(tmp_path):
    s = TaskStore(tmp_path / "t.json")
    s.add("Buy milk")
    s.add("Call mum")
    assert [t["title"] for t in s.list()] == ["Buy milk", "Call mum"]
    assert [t["id"] for t in s.list()] == [1, 2]


def test_empty_title_rejected(tmp_path):
    with pytest.raises(ValueError):
        TaskStore(tmp_path / "t.json").add("   ")


def test_remove(tmp_path):
    s = TaskStore(tmp_path / "t.json")
    s.add("a")
    s.add("b")
    s.remove(1)
    assert [t["id"] for t in s.list()] == [2]
    with pytest.raises(KeyError):
        s.remove(99)


def test_cli_list(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    s.add("x")
    assert main(["list"], store=s) == 0
    assert "1. x" in capsys.readouterr().out


def test_done(tmp_path):
    s = TaskStore(tmp_path / "t.json")
    s.add("a")
    assert s.list()[0]["done"] is False
    t = s.done(1)
    assert t["done"] is True
    assert s.list()[0]["done"] is True


def test_done_unknown_id(tmp_path):
    s = TaskStore(tmp_path / "t.json")
    s.add("a")
    with pytest.raises(KeyError):
        s.done(99)


def test_done_twice(tmp_path):
    s = TaskStore(tmp_path / "t.json")
    s.add("a")
    s.done(1)
    assert s.done(1)["done"] is True
    assert s.list()[0]["done"] is True


def test_cli_done(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    s.add("x")
    assert main(["done", "1"], store=s) == 0
    assert capsys.readouterr().out == "done 1\n"
    assert main(["done", "1"], store=s) == 0
    assert capsys.readouterr().out == "done 1\n"
    assert s.list()[0]["done"] is True


def test_cli_done_unknown_id(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    assert main(["done", "99"], store=s) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "no task 99" in captured.err


def test_cli_list_markers(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    s.add("Buy milk")
    s.add("Call mum")
    s.done(1)
    assert main(["list"], store=s) == 0
    assert capsys.readouterr().out == "[x] 1. Buy milk\n[ ] 2. Call mum\n2 tasks\n"


def test_cli_list_legacy_file(tmp_path, capsys):
    path = tmp_path / "t.json"
    path.write_text('[{"id": 1, "title": "old"}]')
    before = path.read_bytes()
    s = TaskStore(path)
    assert main(["list"], store=s) == 0
    assert capsys.readouterr().out == "[ ] 1. old\n1 task\n"
    assert path.read_bytes() == before


def test_cli_list_count_empty(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    assert main(["list"], store=s) == 0
    assert capsys.readouterr().out == "0 tasks\n"


def test_cli_list_count_one(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    s.add("Buy milk")
    assert main(["list"], store=s) == 0
    assert capsys.readouterr().out == "[ ] 1. Buy milk\n1 task\n"


def test_cli_list_count_several(tmp_path, capsys):
    s = TaskStore(tmp_path / "t.json")
    s.add("Buy milk")
    s.add("Call mum")
    s.add("Pay rent")
    s.done(2)
    assert main(["list"], store=s) == 0
    assert capsys.readouterr().out == "[ ] 1. Buy milk\n[x] 2. Call mum\n[ ] 3. Pay rent\n3 tasks\n"
