"""Local command and private shared state for Dad Home's picture viewer."""
from __future__ import annotations

import fcntl
import json
import os
import re
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal, Self
from urllib.parse import urlencode
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from .kit import settings
from .web.images import IMAGE_ROOT, directory
from .web.picture_viewer import EQUIPMENT, VIEWER_ROUTE, Folder, displayable, equipment_folders, natural_key

VIEWER_ORIGIN = "https://dadscomputer.tailb8fc54.ts.net"
GROUP_ID = "peavey-speakers"
SPEAKERS = tuple(f"{EQUIPMENT}/Peavey_115-TF_Speaker_{number}" for number in (1, 2))


class ViewerCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["select", "next", "previous", "inventory", "list"]
    equipment: str | None = Field(default=None, min_length=1, max_length=4096)

    @model_validator(mode="after")
    def validate_equipment(self) -> Self:
        if (self.action == "select") != (self.equipment is not None):
            raise ValueError("equipment is required for select only")
        if self.equipment and any(ord(char) < 32 for char in self.equipment):
            raise ValueError("invalid equipment name")
        return self


class Selection(BaseModel):
    revision: str
    folder: str
    index: int = Field(ge=0)


class InventoryEntry(BaseModel):
    id: str
    name: str
    model: str | None
    model_status: Literal["folder_label", "unknown"]
    photo_count: int


class InventoryResult(BaseModel):
    status: Literal["ok"] = "ok"
    basis: Literal["photo_folders"] = "photo_folders"
    summary: str
    entries: list[InventoryEntry]
    review_folders: list[str]


def inventory(root: Path, folders: list[Folder]) -> InventoryResult:
    excluded = {"review", "unclassified", "unsorted", "misc", "miscellaneous",
                "archive", "archives", "backup", "backups", "duplicates",
                "non equipment"}
    entries = []
    review_folders = []
    with directory(root) as fd, os.scandir(fd) as children:
        for child in children:
            if (displayable(child.name) and child.is_dir(follow_symlinks=False)
                    and ({"review", "unclassified", "unsorted"} & set(normalize(child.name).split()))):
                review_folders.append(child.name)
    for folder in folders:
        _, label, *nested = folder.path.split("/")
        if nested or label.startswith("."):
            continue
        normalized = normalize(label)
        if label.casefold().endswith(".zip"):
            continue
        if excluded & set(normalized.split()) or "non equipment" in normalized:
            review_folders.append(folder.path)
            continue
        words = folder.label.split()
        # Equipment labels put the model immediately after the maker.
        candidate = words[1] if len(words) > 1 else ""
        model = candidate if re.fullmatch(r"(?=.*[A-Z])(?=.*[0-9])[A-Z0-9]+(?:-[A-Z0-9]+)*", candidate) else None
        entries.append(InventoryEntry(
            id=folder.path, name=folder.label, model=model,
            model_status="folder_label" if model else "unknown",
            photo_count=len(folder.images),
        ))
    empty = sum(entry.photo_count == 0 for entry in entries)
    photos = sum(entry.photo_count for entry in entries)
    summary = (f"Photo catalog: {len(entries)} equipment folders and {photos} photos. "
               f"Folders without photos: {empty}. This is a photo-based inventory.")
    if review_folders:
        summary += f" Folders set aside for review: {len(review_folders)}."
    return InventoryResult(summary=summary, entries=entries,
                           review_folders=sorted(review_folders, key=natural_key))


def selectable_folders(folders: list[Folder]) -> list[Folder]:
    sources = [folder for folder in folders if folder.path in SPEAKERS]
    if not sources:
        return folders
    return [*folders, Folder(path=GROUP_ID, label="Peavey speakers", images=[
        picture.model_copy(update={"source": folder.label})
        for folder in sources for picture in folder.images
    ])]


def normalize(name: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", name.casefold()))


def matches(query: str, folders: list[Folder]) -> list[Folder]:
    # A slash-containing value is an opaque catalog ID, never a filesystem argument.
    exact_id = [folder for folder in folders if folder.path == query]
    if exact_id:
        return exact_id
    query = query.strip()
    if "/" in query:
        return [folder for folder in folders if folder.path == query]
    key = normalize(query)
    if not key:
        return []
    labels = [(folder, normalize(folder.label)) for folder in folders]
    exact = [folder for folder, label in labels if key == label]
    if exact:
        return exact
    tokens = set(key.split())
    return [folder for folder, label in labels if tokens <= set(label.split())]


class SelectionStore:
    """Use one owner-only directory as both the file boundary and writer lock."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    @contextmanager
    def locked(self, *, write: bool = False):
        if write:
            self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(self.directory, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
        try:
            info = os.fstat(fd)
            if info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise PermissionError("viewer state directory must be private to Dad's account")
            fcntl.flock(fd, fcntl.LOCK_EX if write else fcntl.LOCK_SH)
            yield fd
        finally:
            os.close(fd)

    @staticmethod
    def load(fd: int) -> Selection | None:
        try:
            file = os.open("selection.json", os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd)
        except FileNotFoundError:
            return None
        with os.fdopen(file, "rb") as state:
            return Selection.model_validate_json(state.read(4096))

    def read(self) -> Selection | None:
        try:
            with self.locked() as fd:
                return self.load(fd)
        except FileNotFoundError:
            return None

    def save(self, selection: Selection) -> None:
        with NamedTemporaryFile(dir=self.directory, delete=False) as state:
            temporary = Path(state.name)
            try:
                state.write(selection.model_dump_json().encode() + b"\n")
                state.close()
                temporary.replace(self.directory / "selection.json")
            finally:
                temporary.unlink(missing_ok=True)


def run(command: ViewerCommand, root: Path, store: SelectionStore) -> dict:
    catalog = equipment_folders(root)
    if command.action in ("inventory", "list"):
        return inventory(root, catalog).model_dump()
    folders = selectable_folders(catalog)
    if command.action == "select":
        options = matches(command.equipment or "", folders)
        if len(options) != 1:
            return {"status": "ambiguous" if options else "not_found",
                    "options": [{"id": item.path, "name": item.label} for item in options]}
    with store.locked(write=True) as fd:
        index = 0
        if command.action == "select":
            folder = options[0]
        else:
            active = store.load(fd)
            folder = next((item for item in folders if active and item.path == active.folder), None)
            if folder is None:
                return {"status": "no_selection"}
            if folder.images:
                direction = 1 if command.action == "next" else -1
                index = (min(active.index, len(folder.images) - 1) + direction) % len(folder.images)
        store.save(Selection(revision=uuid4().hex, folder=folder.path, index=index))
    count = len(folder.images)
    query = urlencode({"folder": folder.path, "image": index + 1}) if count else urlencode({"folder": folder.path})
    return {"status": "ok" if count else "no_images", "id": folder.path, "name": folder.label,
            "image_count": count, "image_number": index + 1 if count else None,
            "viewer_url": f"{VIEWER_ORIGIN}{VIEWER_ROUTE}?{query}"}


def main() -> int:
    try:
        payload = sys.stdin.buffer.read(65537)
        if len(payload) > 65536:
            print(json.dumps({"status": "invalid_request"}))
            return 2
        command = ViewerCommand.model_validate_json(payload)
    except ValidationError:
        print(json.dumps({"status": "invalid_request"}))
        return 2
    try:
        result = run(command, Path(os.environ.get("DAD_HOME_IMAGE_ROOT", IMAGE_ROOT)),
                     SelectionStore(settings().picture_viewer_state))
    except (OSError, ValidationError):
        print(json.dumps({"status": "unavailable"}))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
