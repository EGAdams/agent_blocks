"""The only composition root: the one module that names concrete classes and real paths."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from .activity import TaskActivity
from .operations import IOperation, catalog
from .sources import PcMonitorSource, SshConnectionsSource, WorkerQueueSource
from .stores import FileNoteStore, JsonPlanStore
from .system import SubprocessRunner
from .transcribe import WhisperTranscriber

PACKAGE = Path(__file__).resolve().parent
REPO = PACKAGE.parents[1]


@dataclass(frozen=True)
class Settings:
    home: Path
    model: str = "base.en"
    port: int = 8800
    current_note_id: str = "20261201-000642-9ef2"

    viewer_state_dir: Path | None = None

    @property
    def picture_viewer_state(self) -> Path:
        return self.viewer_state_dir or self.home / "picture-viewer"

    @property
    def audio(self) -> Path:
        return self.home / "audio"

    @property
    def whisper_python(self) -> Path:
        return self.home / "venv" / "bin" / "python"


def settings() -> Settings:
    # The Dad Bridge reports changes inside its workspace. This private directory
    # contains only the viewer command state, which also changes on repeat selections.
    default_state = PACKAGE / "viewer_runtime"
    return Settings(viewer_state_dir=Path(os.environ.get("DAD_HOME_VIEWER_STATE_DIR", default_state)),
                    home=Path(os.environ.get("DAD_HOME_DATA", Path.home() / ".local/share/dad_home")),
                    model=os.environ.get("DAD_HOME_MODEL", "base.en"),
                    port=int(os.environ.get("DAD_HOME_PORT", "8800")),
                    current_note_id=os.environ.get("DAD_HOME_CURRENT_NOTE_ID", Settings.current_note_id))


@dataclass(frozen=True)
class Kit:
    settings: Settings
    runner: SubprocessRunner
    sources: dict
    notes: FileNoteStore
    plan: JsonPlanStore
    operations: dict[str, IOperation]
    activity: TaskActivity


def build(config: Settings | None = None) -> Kit:
    config = config or settings()
    runner = SubprocessRunner()
    sources = {s.name: s for s in (
        WorkerQueueSource(REPO / "adws/adw_data/post_office", Path.home() / ".local/share/machine_supervisor/handoffs"),
        SshConnectionsSource(runner, Path.home() / ".ssh/config"),
        PcMonitorSource())}
    notes = FileNoteStore(config.home / "notes")
    plan = JsonPlanStore(config.home / "plan.json")
    transcriber = WhisperTranscriber(runner, config.whisper_python, PACKAGE / "whisper_worker.py", config.model)
    activity = TaskActivity(REPO / "adws/adw_data/post_office",
                            Path.home() / ".local/share/machine_supervisor/handoffs")
    return Kit(config, runner, sources, notes, plan,
               catalog(sources, notes, plan, transcriber, config.audio, activity), activity)
