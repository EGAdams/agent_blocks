"""Transactional, persistent duplicate protection and per-draft approval."""
from contextlib import closing, contextmanager
from hashlib import sha256
import hmac
import json
from pathlib import Path
import secrets
import sqlite3
import time

from .requests import MailError
from .service import digest

APPROVAL_SECONDS = 15 * 60


class SqliteDrafts:
    def __init__(self, path: Path) -> None:
        self._path = path
        with self._db() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS drafts (
                id TEXT PRIMARY KEY, content TEXT NOT NULL, content_key TEXT NOT NULL,
                approval_hash TEXT NOT NULL, created REAL NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS sends (
                content_key TEXT PRIMARY KEY, draft_id TEXT NOT NULL, state TEXT NOT NULL)""")

    @contextmanager
    def _db(self):
        with closing(sqlite3.connect(self._path, timeout=10)) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            yield db

    @staticmethod
    def _hash(draft_id: str, token: str, encoded: str) -> str:
        return sha256(f"{draft_id}:{token}:{encoded}".encode()).hexdigest()

    def create(self, content: dict) -> tuple[str, str]:
        draft_id, token = secrets.token_hex(16), secrets.token_urlsafe(32)
        encoded = json.dumps(content)
        with self._db() as db:
            db.execute("INSERT INTO drafts VALUES (?, ?, ?, ?, ?)",
                       (draft_id, encoded, digest(content), self._hash(draft_id, token, encoded), time.time()))
        return draft_id, token

    def approved(self, draft_id: str, token: str) -> dict:
        with self._db() as db:
            row = db.execute("SELECT content, approval_hash, created FROM drafts WHERE id=?", (draft_id,)).fetchone()
        if not row or not hmac.compare_digest(row[1], self._hash(draft_id, token, row[0])):
            raise MailError("That approval does not match the draft. Ask Dad to approve a fresh preview.")
        if not 0 <= time.time() - row[2] <= APPROVAL_SECONDS:
            raise MailError("That draft approval expired. Prepare and read back a fresh draft.")
        return json.loads(row[0])

    def status(self, draft_id: str) -> dict:
        with self._db() as db:
            row = db.execute("""SELECT sends.state, sends.draft_id FROM drafts
                                LEFT JOIN sends USING(content_key) WHERE drafts.id=?""", (draft_id,)).fetchone()
        if row is None:
            raise MailError("That draft was not found.")
        state, original = row
        return {"draft_id": draft_id, "submission": state or "draft", "recipient_delivery_confirmed": False,
                **({"attempted_draft_id": original} if original else {})}

    def reserve(self, draft_id: str, key: str) -> bool:
        with self._db() as db:
            return db.execute("INSERT OR IGNORE INTO sends VALUES (?, ?, 'pending')",
                              (key, draft_id)).rowcount == 1

    def settle(self, draft_id: str, key: str, state: str) -> None:
        with self._db() as db:
            db.execute("UPDATE sends SET state=? WHERE content_key=? AND draft_id=? AND state='pending'",
                       (state, key, draft_id))
