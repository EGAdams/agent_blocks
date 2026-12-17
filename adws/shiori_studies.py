"""Shiori's structured study memory. This entry point never opens a terminal."""
import argparse
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import lancedb
import pyarrow as pa

from dad_text_study import JEALOUSY_FOLDER, Study, Verse, save_study, topic_folder
from dad_todo_pager import require_private_session


TABLE = "shiori_study_verses"
SCHEMA = pa.schema([
    ("study_key", pa.string()),
    ("position", pa.int64()),
    ("topic", pa.string()),
    ("translation", pa.string()),
    ("verse", pa.string()),
])


class ShioriStudies:
    def __init__(self, root: Path):
        self.root = root

    def _open(self):
        return lancedb.connect(self.root / "lance")

    @staticmethod
    def _key(topic: str, translation: str) -> str:
        folder = topic_folder(topic)
        # Keep the LanceDB key stable across the archive directory rename.
        topic_key = "jealousy" if folder == JEALOUSY_FOLDER else folder.casefold()
        identity = json.dumps([topic_key, translation.strip().casefold()])
        return sha256(identity.encode()).hexdigest()

    @staticmethod
    def _rows(table, key: str) -> list[dict]:
        # The predicate contains only a locally computed hexadecimal digest.
        rows = table.search().where(f"study_key = '{key}'").limit(None).to_list()
        return sorted(rows, key=lambda row: row["position"])

    def save(self, study: Study) -> int:
        self.root.mkdir(parents=True, mode=0o700, exist_ok=True)
        require_private_session(self.root)
        key = self._key(study.topic, study.translation)
        with (self.root / "write.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            table = self._open().create_table(TABLE, schema=SCHEMA, exist_ok=True)
            existing = self._rows(table, key)
            batch = study.new_verses([
                Verse.model_validate_json(row["verse"]).reference for row in existing
            ])
            if batch.verses:
                table.add([
                    {"study_key": key, "position": position, "topic": study.topic,
                     "translation": study.translation, "verse": verse.model_dump_json()}
                    for position, verse in enumerate(batch.verses, start=len(existing))
                ])
            return len(batch.verses)

    def get(self, topic: str, translation: str) -> Study | None:
        key = self._key(topic, translation)
        if not self.root.exists():
            return None
        require_private_session(self.root)
        db = self._open()
        if TABLE not in db.list_tables().tables:
            return None
        rows = self._rows(db.open_table(TABLE), key)
        if not rows:
            return None
        return Study(
            topic=rows[0]["topic"], translation=rows[0]["translation"],
            verses=[Verse.model_validate_json(row["verse"]) for row in rows],
        )


def save_verified(store: ShioriStudies, archives: Path, study: Study) -> int:
    # Both destinations deduplicate independently so a partial save can be retried.
    save_study(archives, study)
    return store.save(study)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("save", help="read verified Study JSON from stdin")
    get = commands.add_parser("get", help="return saved Study JSON")
    get.add_argument("--topic", required=True)
    get.add_argument("--translation", default="KJV")
    args = parser.parse_args()
    os.umask(0o077)
    store = ShioriStudies(Path.home() / ".local" / "share" / "shiori" / "studies")
    if args.action == "save":
        print(json.dumps({"added": save_verified(store, Path.home() / "Studies", Study.model_validate_json(sys.stdin.read()))}))
        return 0
    study = store.get(args.topic, args.translation)
    if study is None:
        print("No saved study for that topic and translation.", file=sys.stderr)
        return 1
    print(study.model_dump_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
