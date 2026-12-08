"""Tiny JSON-backed task store."""

import json
from pathlib import Path


class TaskStore:
    def __init__(self, path: Path):
        self.path = Path(path)

    def _load(self) -> list[dict]:
        if not self.path.exists():
            return []
        return json.loads(self.path.read_text())

    def _save(self, tasks: list[dict]) -> None:
        self.path.write_text(json.dumps(tasks, indent=2))

    def add(self, title: str) -> dict:
        title = title.strip()
        if not title:
            raise ValueError("title must not be empty")
        tasks = self._load()
        task = {
            "id": max((t["id"] for t in tasks), default=0) + 1,
            "title": title,
            "done": False,
        }
        tasks.append(task)
        self._save(tasks)
        return task

    def list(self) -> list[dict]:
        return self._load()

    def remove(self, task_id: int) -> None:
        tasks = self._load()
        kept = [t for t in tasks if t["id"] != task_id]
        if len(kept) == len(tasks):
            raise KeyError(task_id)
        self._save(kept)

    def done(self, task_id: int) -> dict:
        tasks = self._load()
        for t in tasks:
            if t["id"] == task_id:
                t["done"] = True
                self._save(tasks)
                return t
        raise KeyError(task_id)
