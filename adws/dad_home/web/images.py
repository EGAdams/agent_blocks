"""Read-only raster gallery rooted at Dad's image directory."""
from __future__ import annotations

import os
import stat
from contextlib import contextmanager
from html import escape
from pathlib import Path
from urllib.parse import quote_from_bytes, unquote_to_bytes

GALLERY_ROUTE = "/images"
IMAGE_PREFIX = GALLERY_ROUTE + "/file/"
IMAGE_ROOT = Path("/home/adamsl/images")
MAX_IMAGE_BYTES = 25_000_000
MAX_DEPTH = 16
DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
FORMATS = {
    ".png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    ".jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".gif": ("image/gif", (b"GIF87a", b"GIF89a")),
    ".webp": ("image/webp", (b"RIFF",)),
}
FORMATS[".jpeg"] = FORMATS[".jpg"]


@contextmanager
def directory(name: str | Path, parent: int | None = None):
    fd = os.open(name, DIRECTORY_FLAGS, dir_fd=parent)
    try:
        yield fd
    finally:
        os.close(fd)


@contextmanager
def raster(parent: int, name: str):
    kind, signatures = FORMATS[Path(name).suffix.lower()]
    fd = os.open(name, FILE_FLAGS, dir_fd=parent)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_IMAGE_BYTES:
            raise ValueError("unsupported file")
        with os.fdopen(fd, "rb", closefd=False) as file:
            header = file.peek(12)[:12]
            if not header.startswith(signatures) or (kind == "image/webp" and header[8:12] != b"WEBP"):
                raise ValueError("unsupported image")
            yield kind, file
    finally:
        os.close(fd)


def image_bytes(root: Path, encoded_path: str) -> tuple[str, bytes] | None:
    parts = [os.fsdecode(unquote_to_bytes(part)) for part in encoded_path.split("/")]
    if len(parts) > MAX_DEPTH or any(
        part in ("", ".", "..") or any(char in part for char in "/\\\0") for part in parts
    ):
        return None

    def read(parent: int, index: int) -> tuple[str, bytes] | None:
        if index < len(parts) - 1:
            with directory(parts[index], parent) as child:
                return read(child, index + 1)
        with raster(parent, parts[index]) as (kind, file):
            body = file.read(MAX_IMAGE_BYTES + 1)
            return (kind, body) if len(body) <= MAX_IMAGE_BYTES else None

    try:
        with directory(root) as fd:
            return read(fd, 0)
    except (OSError, ValueError, KeyError):
        return None


def image_names(root: Path) -> list[str]:
    names = []
    try:
        with directory(root) as fd:
            for folder, directories, files, parent in os.fwalk(".", dir_fd=fd, follow_symlinks=False):
                relative = Path(folder)
                if len(relative.parts) >= MAX_DEPTH - 1:
                    directories.clear()
                for name in files:
                    if "\\" in name:
                        continue
                    try:
                        with raster(parent, name):
                            names.append((relative / name).as_posix())
                    except (OSError, ValueError, KeyError):
                        continue
    except OSError:
        pass
    return sorted(names, key=str.casefold)


def gallery(root: Path, template: Path) -> bytes:
    cards = []
    for name in image_names(root):
        url = IMAGE_PREFIX + quote_from_bytes(os.fsencode(name))
        label = escape(name.encode("utf-8", errors="replace").decode("utf-8"))
        cards.append(
            f'<a href="{url}"><img src="{url}" alt="" loading="lazy" decoding="async">'
            f'<span>{label}</span></a>'
        )
    content = '<div class="image-grid">' + "".join(cards) + "</div>" if cards else "<p>No images yet.</p>"
    return template.read_text(encoding="utf-8").format(content=content).encode("utf-8")
