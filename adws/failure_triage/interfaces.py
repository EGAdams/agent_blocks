"""The roles Failure Triage is written against. `kit.py` is the only module that names their concretes."""
from __future__ import annotations

from datetime import datetime
from typing import Protocol

from .models import Cluster, Failure, LessonHit, OperationalLesson, OwnerRule


class IFailureSource(Protocol):
    """Read-only: failures recorded somewhere. Never moves, edits or deletes what it reads."""
    name: str

    def read(self) -> list[Failure]: ...


class IFingerprinter(Protocol):
    def normalise(self, error: str) -> str: ...

    def fingerprint(self, agent: str, error: str) -> str: ...


class IClusterLedger(Protocol):
    def load(self) -> dict[str, Cluster]: ...

    def save(self, clusters: dict[str, Cluster]) -> None: ...


class IOwnerTable(Protocol):
    def match(self, agent: str, normalised_error: str, source: str = "post-office") -> OwnerRule: ...

    def rule(self, name: str) -> OwnerRule | None: ...


class ITriageRouter(Protocol):
    """Hands one cluster to its owner. Returns the post-office task id; raises RouteRefused on a refusal."""

    def send(self, cluster: Cluster, rule: OwnerRule) -> str: ...


class INotifier(Protocol):
    """Sends EG one digest. Returns the post-office task id; raises on failure."""

    def digest(self, subject: str, body: str) -> str: ...


class ICorrectionLog(Protocol):
    """Where a fix is written so the mechanic's next "Seen before" names it."""

    def record(self, cluster: Cluster, correction: str) -> str: ...


class ISecretCheck(Protocol):
    """The Bridge worker's SecretScanner: the kinds of secret a text seems to hold, or []."""

    def found(self, text: str) -> list[str]: ...


class IMonitorFeed(Protocol):
    """The gateway's read-only /monitor routes, with the monitor token. Raises OSError when unreachable."""

    def get(self, path: str, query: dict[str, str]) -> dict: ...


class ILessonStore(Protocol):
    """Shared operational memory: one lesson per cluster, found again by meaning."""

    def get(self, lesson_id: str) -> OperationalLesson | None: ...

    def put(self, lesson: OperationalLesson) -> None: ...          # replaces the lesson with the same id

    def search(self, query: str, agent: str = "", limit: int = 5) -> list[LessonHit]: ...


class ILessonKeeper(Protocol):
    """Brings the lesson of every cluster with failures in this pass up to date. Returns the cluster ids written."""

    def learn(self, clusters: dict[str, Cluster], grouped: dict[str, list[Failure]],
              rule_for: dict[str, OwnerRule | None], now: datetime, dry_run: bool = False) -> list[str]: ...


class RouteRefused(Exception):
    """The post office refused the request (unknown agent, not on the card, not accepted from this sender)."""
