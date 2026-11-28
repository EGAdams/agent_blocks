"""Notes (one JSON file each) and the plan (one JSON file). Writes are atomic: a crash leaves the old file."""
from __future__ import annotations

import fcntl
import json
import os
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .models import Note, PlanItem, PlanState
from .system import now


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(4)}")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


class FileNoteStore:
    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def list(self) -> list[Note]:
        notes = [Note.model_validate_json(p.read_text(encoding="utf-8")) for p in self._folder.glob("*.json")]
        return sorted(notes, key=lambda n: n.updated_at, reverse=True)

    def create(self, title: str) -> Note:
        note_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"
        return self.save(Note(note_id=note_id, title=title or "Untitled"))

    def save(self, note: Note) -> Note:
        saved = note.model_copy(update={"updated_at": now()})
        path = self._folder / f"{saved.note_id}.json"
        if path.is_file():                      # one step back is always kept
            _write(path.with_suffix(".previous"), path.read_text(encoding="utf-8"))
        _write(path, saved.model_dump_json(indent=2))
        return saved


class JsonPlanStore:
    def __init__(self, path: Path) -> None:
        self._path = path

    def list(self) -> list[PlanItem]:
        try:
            return [PlanItem.model_validate(i) for i in json.loads(self._path.read_text(encoding="utf-8"))]
        except FileNotFoundError:
            return []

    def add(self, title: str, state: PlanState) -> PlanItem:
        item = PlanItem(item_id=secrets.token_hex(4), title=title.strip(), state=state, updated_at=now())
        with self._locked():
            self._save([*self.list(), item])
        return item

    def move(self, item_id: str, state: PlanState) -> PlanItem:
        with self._locked():
            items = self.list()
            for index, item in enumerate(items):
                if item.item_id == item_id:
                    items[index] = PlanItem.model_validate({**item.model_dump(), "state": state, "updated_at": now()})
                    self._save(items)
                    return items[index]
        raise KeyError(f"no plan item {item_id}")

    def _save(self, items: list[PlanItem]) -> None:
        _write(self._path, json.dumps([i.model_dump() for i in items], indent=2))

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path.with_suffix(".lock"), "w") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield
