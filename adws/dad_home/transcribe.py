"""ITranscriber over faster-whisper in its own venv, so its large dependencies touch nothing else (Adapter)."""
from __future__ import annotations

from pathlib import Path

from .interfaces import ICommandRunner


class WhisperTranscriber:
    def __init__(self, runner: ICommandRunner, python: Path, worker: Path, model: str) -> None:
        self._runner, self._python, self._worker, self._model = runner, python, worker, model

    def transcribe(self, audio: Path) -> str:
        if not self._python.is_file():
            raise RuntimeError("transcription is not installed: run adw_dad_home_install.py")
        code, out = self._runner.run([str(self._python), str(self._worker), self._model, str(audio)], timeout=600)
        if code != 0:
            raise RuntimeError(f"transcription failed: {out[-600:]}")
        return out.strip()
