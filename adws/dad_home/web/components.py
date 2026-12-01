"""Private component snapshots and Linux filesystem notifications for Dad Home."""
from __future__ import annotations

import ctypes
import os
import select
import struct
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from ..models import Note

EVENT = struct.Struct("iIII")
CHANGED = 0x0008 | 0x0040 | 0x0080 | 0x0200  # close-write, moved from/to, delete
WATCH_LOST = 0x0400 | 0x0800 | 0x8000  # delete/move self, ignored
OVERFLOW = 0x4000
DONT_FOLLOW = 0x02000000
HEARTBEAT = 5


class NoteContent(BaseModel):
    title: str
    text: str


class CurrentNoteSnapshot(BaseModel):
    id: Literal["current-note"] = "current-note"
    revision: str
    data: NoteContent | None


def current_note(read_note: Callable[[str], Note], note_id: str) -> CurrentNoteSnapshot:
    try:
        note = read_note(note_id)
    except FileNotFoundError:
        return CurrentNoteSnapshot(revision="missing", data=None)
    return CurrentNoteSnapshot(revision=note.revision, data=NoteContent(title=note.title, text=note.text))


@contextmanager
def watch_notes(folder: Path) -> Iterator[int]:
    # Watch the directory: atomic saves replace the note inode.
    folder.mkdir(parents=True, exist_ok=True)
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
    if fd < 0:
        raise OSError(ctypes.get_errno(), "cannot open note watcher")
    try:
        if libc.inotify_add_watch(fd, os.fsencode(folder), CHANGED | WATCH_LOST | DONT_FOLLOW) < 0:
            raise OSError(ctypes.get_errno(), "cannot watch notes")
        yield fd
    finally:
        os.close(fd)


def note_changed(fd: int, filename: bytes) -> bool:
    events = os.read(fd, 65536)
    changed = False
    offset = 0
    while offset < len(events):
        _, mask, _, length = EVENT.unpack_from(events, offset)
        offset += EVENT.size
        name = events[offset:offset + length].partition(b"\0")[0]
        offset += length
        if mask & WATCH_LOST:
            raise OSError("notes directory moved or removed")
        changed |= name == filename or bool(mask & OVERFLOW)
    return changed


def wait_for_note_change(fd: int, filename: bytes, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        ready, _, _ = select.select([fd], [], [], max(0, deadline - time.monotonic()))
        if not ready:
            return False
        if note_changed(fd, filename):
            return True
        if time.monotonic() >= deadline:
            return False


def component_events(
    read_components: Callable[[], list[dict]],
    wait_for_change: Callable[[float], bool],
) -> Iterator[tuple[str | None, dict | None]]:
    revisions: dict[str, str] = {}
    event = "snapshot"
    deadline = time.monotonic() + HEARTBEAT
    while True:
        updates = [component for component in read_components()
                   if revisions.get(component["id"]) != component["revision"]]
        if updates or event == "snapshot":
            revisions.update((component["id"], component["revision"]) for component in updates)
            yield event, {"version": 1, "components": updates}
        event = "update"
        while True:
            changed = wait_for_change(max(0, deadline - time.monotonic()))
            if time.monotonic() >= deadline:
                yield None, None
                deadline = time.monotonic() + HEARTBEAT
            if changed:
                break
