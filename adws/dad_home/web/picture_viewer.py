"""Equipment folder catalog for the Dad Home picture viewer."""
from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import quote_from_bytes

from pydantic import BaseModel

from .images import MAX_DEPTH, directory, image_bytes, raster

VIEWER_ROUTE = "/picture_viewer.html"
CATALOG_ROUTE = "/dad/api/picture-viewer"
PICTURE_PREFIX = "/dad/picture-viewer/file/"
EQUIPMENT = "church_audio_equipment"


class Picture(BaseModel):
    name: str
    url: str
    source: str | None = None


class Folder(BaseModel):
    path: str
    label: str
    images: list[Picture]


def natural_key(name: str) -> tuple:
    parts = re.split(r"([0-9]+)", name.casefold())
    return tuple(int(part) if index % 2 else part for index, part in enumerate(parts)), name


def displayable(name: str) -> bool:
    return "\\" not in name and not any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in name)


def equipment_folders(root: Path) -> list[Folder]:
    folders = []
    with directory(root) as images, directory(EQUIPMENT, images) as equipment:
        for folder, dirs, files, parent in os.fwalk(".", dir_fd=equipment, follow_symlinks=False):
            relative = Path(folder)
            dirs[:] = [name for name in dirs if displayable(name)]
            if len(relative.parts) >= MAX_DEPTH - 2:
                dirs.clear()
            if not relative.parts:
                continue
            pictures = []
            for name in sorted(files, key=natural_key):
                if not displayable(name):
                    continue
                try:
                    with raster(parent, name) as (_, file):
                        info = os.fstat(file.fileno())
                except (OSError, ValueError, KeyError):
                    continue
                encoded = quote_from_bytes(os.fsencode((relative / name).as_posix()))
                pictures.append(Picture(
                    name=name,
                    url=f"{PICTURE_PREFIX}{encoded}?v={info.st_ino}-{info.st_mtime_ns}-{info.st_ctime_ns}",
                ))
            folders.append(Folder(
                path=(Path(EQUIPMENT) / relative).as_posix(),
                label=" / ".join(part.replace("_", " ") for part in relative.parts),
                images=pictures,
            ))
    return sorted(folders, key=lambda folder: natural_key(folder.path))


def picture_bytes(root: Path, encoded_path: str) -> tuple[str, bytes] | None:
    # Keep the equipment component fixed, then reuse descriptor-relative gallery reads.
    if "/" not in encoded_path:
        return None
    return image_bytes(root, f"{EQUIPMENT}/{encoded_path}")
