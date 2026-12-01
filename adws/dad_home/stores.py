"""Notes (one JSON file each) and the plan (one JSON file). Writes are atomic: a crash leaves the old file."""
from __future__ import annotations

import fcntl
import json
import os
import re
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from .models import NOTE_ID, Note, PlanItem, PlanState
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

    def _path(self, note_id: str, trashed: bool = False) -> Path:
        if not re.fullmatch(NOTE_ID, note_id):
            raise ValueError("invalid note id")
        path = self._folder / (".trash" if trashed else "") / f"{note_id}.json"
        if path.is_symlink() or path.parent.is_symlink():
            raise ValueError("note must be in its own store")
        return path

    def read(self, note_id: str, trashed: bool = False) -> Note:
        return Note.model_validate_json(self._path(note_id, trashed).read_text(encoding="utf-8"))

    def create(self, title: str, text: str = "") -> Note:
        note_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"
        return self.save(Note(note_id=note_id, title=title or "Untitled", text=text))

    @contextmanager
    def _locked(self) -> Iterator[None]:
        self._folder.mkdir(parents=True, exist_ok=True)
        with open(self._folder / ".lock", "a") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            yield

    def save(self, note: Note, expected_revision: str | None = None) -> Note:
        with self._locked():
            saved = note.model_copy(update={"updated_at": now()})
            path = self._path(saved.note_id)
            if expected_revision is not None and (not path.is_file() or self.read(saved.note_id).revision != expected_revision):
                raise ValueError("note changed; read it again before saving")
            if path.is_file():
                _write(path.with_suffix(".previous"), path.read_text(encoding="utf-8"))
            _write(path, saved.model_dump_json(indent=2))
            return saved

    def trash(self, note_id: str, expected_revision: str) -> Note:
        with self._locked():
            note = self.read(note_id)
            if not expected_revision or note.revision != expected_revision:
                raise ValueError("note changed; read it again before deleting")
            target = self._path(note_id, True)
            target.parent.mkdir(exist_ok=True)
            if target.exists():
                raise ValueError("a previous trashed copy already exists")
            os.replace(self._path(note_id), target)
            return note

    def restore(self, note_id: str) -> Note:
        with self._locked():
            target = self._path(note_id)
            if target.exists():
                raise ValueError("a live note already has this id")
            note = self.read(note_id, True)
            os.replace(self._path(note_id, True), target)
            return note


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
