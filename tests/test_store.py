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
