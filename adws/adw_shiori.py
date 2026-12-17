"""Read-only Shiori requests. No terminal access or arbitrary file names."""
import json
import os
from pathlib import Path
import re
import socket
import sys
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from dad_home.kit import settings
from dad_text_study import reopen_study, study_frame, topic_folder
from shiori_library import library, search


class Lookup(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)
    action: Literal["search", "open"]
    query: str = Field(min_length=1, max_length=100)
    page: int = Field(default=1, ge=1, le=10000)


def parse(text: str) -> Lookup:
    text = text.strip()
    if text.startswith("{"):
        return Lookup.model_validate_json(text)
    match = re.fullmatch(
        r"(?:shiori,?\s+)?(find|search for|open|reopen|read)\s+"
        r"(?:(?:my|the)\s+)?(?:study (?:on|about) )?(.+?)[.?!]?", text, re.I)
    if not match:
        raise ValueError("Use find or open with a topic")
    action = "search" if match[1].lower() in ("find", "search for") else "open"
    return Lookup(action=action, query=match[2])


def lookup(request: Lookup, notes: Path, studies: Path) -> dict:
    if request.action == "search":
        hits = search(library(notes, studies), request.query)
        return {"matches": [hit.model_dump() for hit in hits], "ask_to_choose": len(hits) > 1}
    folder = studies / topic_folder(request.query)
    archive = folder / "study.txt"
    if any(path.is_symlink() for path in (studies, folder, archive)) or not archive.is_file():
        raise ValueError("No local study")
    sections, metadata = reopen_study(studies, request.query)
    screen = study_frame(sections, os.terminal_size((80, 30)), request.page)
    return {"topic": metadata["topic"], "page": screen["page"], "pages": screen["pages"],
            "readback": "\n".join(line.strip() for line in screen["frame"] if line.strip())}


if __name__ == "__main__":
    try:
        if socket.gethostname().lower() != "dadscomputer":
            raise PermissionError()
        result = lookup(parse(sys.stdin.read()), settings().home / "notes", Path.home() / "Studies")
        print("DONE: " + json.dumps(result))
    except (ValueError, OSError, IndexError):
        print("REFUSED: Use find or open with a local study topic or search phrase.")
        sys.exit(1)
