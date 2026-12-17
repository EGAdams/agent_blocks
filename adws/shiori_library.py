"""Search Dad's existing local notes and study archives without changing them."""
import argparse
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
import re
import sqlite3
from typing import Literal

from pydantic import BaseModel

from dad_home.kit import settings
from dad_home.models import NOTE_ID
from dad_home.stores import FileNoteStore


class Document(BaseModel):
    kind: Literal["note", "study"]
    source: str
    title: str
    text: str


class Match(BaseModel):
    kind: Literal["note", "study"]
    source: str
    title: str
    excerpt: str


def library(notes: Path, studies: Path) -> Iterator[Document]:
    if notes.is_symlink():
        raise ValueError("Notes must be a local directory")
    store = FileNoteStore(notes)
    for record in sorted(notes.glob("*.json")):
        if record.is_symlink() or not record.is_file() or not re.fullmatch(NOTE_ID, record.stem):
            continue
        try:
            note = store.read(record.stem)
        except FileNotFoundError:  # The note may have been trashed during this search.
            continue
        yield Document(kind="note", source=note.note_id, title=note.title, text=note.text)
    if studies.is_symlink():
        raise ValueError("Studies must be a local directory")
    for archive in sorted(studies.glob("*/study.txt")):
        if archive.parent.is_symlink() or archive.is_symlink() or not archive.is_file():
            continue
        yield Document(kind="study", source=str(archive.relative_to(studies)),
                       title=archive.parent.name, text=archive.read_text(encoding="utf-8"))


def search(documents: Iterator[Document], query: str, limit: int = 5) -> list[Match]:
    words = list(dict.fromkeys(re.findall(r"[^\W_]+", query.casefold())))
    if not words:
        return []
    # Partial matches allow spoken descriptions to include words absent from the document.
    expression = " OR ".join(f'"{word}"' for word in words)
    with closing(sqlite3.connect(":memory:")) as index:
        index.execute("CREATE VIRTUAL TABLE library USING fts5(kind UNINDEXED, source UNINDEXED, title, text)")
        index.executemany("INSERT INTO library VALUES (?, ?, ?, ?)", (
            (doc.kind, doc.source, doc.title, doc.text) for doc in documents
        ))
        rows = index.execute(
            "SELECT kind, source, title, snippet(library, -1, '', '', ' … ', 24) "
            "FROM library WHERE library MATCH ? "
            "ORDER BY bm25(library, 0, 0, 3, 1), kind, source LIMIT ?", (expression, limit)
        )
        return [Match(kind=kind, source=source, title=title, excerpt=excerpt)
                for kind, source, title, excerpt in rows]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="topic, words, or remembered description")
    args = parser.parse_args()
    notes = settings().home / "notes"
    for match in search(library(notes, Path.home() / "Studies"), args.query):
        print(match.model_dump_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
