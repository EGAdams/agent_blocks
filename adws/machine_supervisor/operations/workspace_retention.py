"""Archive closed and dormant request workspaces, independent of the model's quota."""
from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path
from urllib.error import HTTPError

from ..interfaces import IClock, IIdleRequests, ILock, IRunLog, IWorkspaceArchive
from .locks import request_lock

DORMANT = timedelta(days=7)
UNTOUCHED = timedelta(hours=1)
TERMINAL = {"completed", "failed", "cancelled"}
FINISHED_TASKS = {"succeeded", "failed", "cancelled"}
DORMANT_PHASES = {"blocked", "idle", "waiting", "queued"}
ARCHIVES_PER_PASS = 4


class WorkspaceRetention:
    def __init__(self, source: IIdleRequests, storage: IWorkspaceArchive, stamp: Path,
                 lock: ILock, clock: IClock, log: IRunLog) -> None:
        self._source, self._storage, self._stamp = source, storage, stamp
        self._lock, self._clock, self._log = lock, clock, log

    def run(self, *, manual: bool = False) -> tuple[list[str], list[str]]:
        with self._lock.hold("workspace-retention") as mine:
            now = self._clock.now().timestamp()
            if not mine or (not manual and not self._due(now)):
                return [], []
            archived, errors = self._sweep(now, limit=None if manual else ARCHIVES_PER_PASS)
            # Drain a backlog in bounded passes before returning to the daily schedule.
            if manual or len(archived) < ARCHIVES_PER_PASS:
                self._stamp.parent.mkdir(parents=True, exist_ok=True)
                self._stamp.touch()
                os.utime(self._stamp, (now, now))
            return archived, errors

    def _due(self, now: float) -> bool:
        try:
            return now - self._stamp.stat().st_mtime >= timedelta(days=1).total_seconds()
        except FileNotFoundError:
            return True

    def _sweep(self, now: float, limit: int | None) -> tuple[list[str], list[str]]:
        summaries = {row["request_id"]: row for row in self._source.summaries()}
        archived, errors = [], []
        for folder in self._storage.folders():
            if limit is not None and len(archived) >= limit:
                break
            request_id = folder.name
            summary = summaries.get(request_id)
            if summary and not self._eligible(summary, now):
                continue
            with self._lock.hold(request_lock(request_id)) as free:
                if not free:
                    continue
                try:
                    view = self._source.request(request_id)
                    if view.get("request_id") == request_id and self._eligible(view, now):
                        result = self._storage.archive(folder, now - UNTOUCHED.total_seconds())
                        if result:
                            archived.append(request_id)
                            self._log.line(f"workspace retention: archived {request_id} ({view['state']}) to {result}")
                except HTTPError as error:
                    if error.code != 404:
                        errors.append(f"{request_id}: Bridge HTTP {error.code}")
                except (OSError, RuntimeError, ValueError) as error:
                    errors.append(f"{request_id}: {error}")
        for error in errors:
            self._log.line(f"workspace retention: {error}")
        return archived, errors

    @staticmethod
    def _eligible(view: dict, now: float) -> bool:
        children = view.get("child_tasks")
        if not isinstance(children, list) or any(not isinstance(task, dict) or task.get("state") not in FINISHED_TASKS
                                                 for task in children):
            return False
        if view.get("state") in TERMINAL:
            return True
        last = view.get("last_progress_at")
        return (view.get("state") == "open" and view.get("phase") in DORMANT_PHASES
                and isinstance(last, (int, float)) and not isinstance(last, bool) and last > 0
                and now - last >= DORMANT.total_seconds())
