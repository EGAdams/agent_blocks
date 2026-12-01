"""Every thing the app can do, as a Command made of named steps. The ADW harness runs each step as one phase.

Adding an operation is one class and one line in `catalog()`; neither the harness nor the web server changes.
"""
from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from .interfaces import INoteStore, IPageSource, IPlanStore, ITaskActivity, ITranscriber
from .models import Note

Context = dict[str, Any]


@dataclass(frozen=True)
class Step:
    name: str
    description: str
    act: Callable[[Context], str]       # returns the line shown in the ADW's terminal


class IOperation(Protocol):
    def steps(self) -> list[Step]: ...


class Hello:
    def steps(self) -> list[Step]:
        def say(context: Context) -> str:
            context["line"] = "Hello world from Dad's computer."
            return context["line"]

        def fail(context: Context) -> str:
            if context["args"].get("fail"):
                raise RuntimeError("asked to fail, so the Terminal page can show a red step")
            return "no failure was asked for"

        return [Step("say_hello", "Prove that an ADW starts, runs and is traced on this computer.", say),
                Step("check_result", "Fail on request, to exercise the red step on the Terminal page.", fail)]


class ReadPage:
    def __init__(self, source: IPageSource) -> None:
        self._source = source

    def steps(self) -> list[Step]:
        def read(context: Context) -> str:
            context["data"] = self._source.read().model_dump()
            context["line"] = f"read the {self._source.name} page"
            return context["line"]

        return [Step(f"read_{self._source.name}", f"Collect the {self._source.name} page from this computer, "
                                                  "read only.", read)]


class SaveNote:
    """Existing Notes Command: browser and Bridge/Codex use this same traced lifecycle."""
    def __init__(self, notes: INoteStore) -> None:
        self._notes = notes

    def steps(self) -> list[Step]:
        def check(context: Context) -> str:
            from .note_requests import NoteRequest
            context["request"] = NoteRequest.model_validate(context["args"])
            return "the note request is well formed"

        def execute(context: Context) -> str:
            request = context["request"]
            action, note_id = request.action, request.note_id
            if action == "list":
                context["data"] = {"notes": [n.model_dump() for n in self._notes.list()]}
                context["line"] = f"listed {len(context['data']['notes'])} notes on this computer"
                return context["line"]
            if action == "read":
                note = self._notes.read(note_id)
            elif action == "trash":
                note = self._notes.trash(note_id, request.expected_revision)
            elif action == "restore":
                note = self._notes.restore(note_id)
            elif action == "append":
                old = self._notes.read(note_id)
                appended = Note.model_validate({**old.model_dump(), "text": old.text + request.text})
                note = self._notes.save(appended, request.expected_revision)
            elif note_id:
                old = self._notes.read(note_id)
                changes = {key: getattr(request, key) for key in ("title", "text") if key in request.model_fields_set}
                note = self._notes.save(old.model_copy(update=changes), request.expected_revision)
            else:
                note = self._notes.create(request.title, request.text)
            context["data"] = {"note": note.model_dump()}
            context["line"] = f"notes {action}: {note.note_id} ({len(note.text)} characters)"
            return context["line"]

        return [Step("check_note", "Validate the note request before touching storage.", check),
                Step("write_note", "Use this computer's Notes store and verify the saved revision.", execute)]


class Transcribe:
    def __init__(self, transcriber: ITranscriber, audio_folder: Path) -> None:
        self._transcriber, self._folder = transcriber, audio_folder

    def steps(self) -> list[Step]:
        def check(context: Context) -> str:
            audio = (self._folder / Path(str(context["args"].get("audio", ""))).name)
            if not audio.is_file() or audio.stat().st_size == 0:
                raise ValueError("the recording is missing or empty")
            context["audio"] = audio
            return f"recording {audio.name}, {audio.stat().st_size} bytes"

        def listen(context: Context) -> str:
            text = self._transcriber.transcribe(context["audio"])
            context["data"] = {"text": text}
            context["line"] = f"transcribed {len(text.split())} words"
            return context["line"]

        return [Step("check_recording", "Confirm the recording arrived before spending time on it.", check),
                Step("transcribe", "Turn the speech into text with Whisper on this computer.", listen)]


class UpdatePlan:
    def __init__(self, plan: IPlanStore) -> None:
        self._plan = plan

    def steps(self) -> list[Step]:
        def apply(context: Context) -> str:
            args = context["args"]
            if args.get("item_id"):
                item = self._plan.move(str(args["item_id"]), args.get("state"))
            else:
                item = self._plan.add(str(args.get("title", "")), args.get("state", "current"))
            context["data"] = {"item": item.model_dump()}
            context["line"] = f"{item.title!r} is now {item.state}"
            return context["line"]

        return [Step("update_plan", "Add a plan item or move it between in progress, current and completed.", apply)]


class ReadActivity:
    def __init__(self, activity: ITaskActivity) -> None:
        self._activity = activity

    def steps(self) -> list[Step]:
        def read(context: Context) -> str:
            context["data"] = self._activity.read(str(context["args"].get("task", "")), None)
            context["line"] = f"read {len(context['data']['lines'])} actions of {context['data']['task']}"
            return context["line"]

        return [Step("read_activity", "Collect one queued task's recorded actions, read only.", read)]


def catalog(sources: Mapping[str, IPageSource], notes: INoteStore, plan: IPlanStore, transcriber: ITranscriber,
            audio_folder: Path, activity: ITaskActivity) -> dict[str, IOperation]:
    return {"hello": Hello(), "note": SaveNote(notes), "transcribe": Transcribe(transcriber, audio_folder),
            "plan": UpdatePlan(plan), "activity": ReadActivity(activity), **{name: ReadPage(source) for name, source in sources.items()}}
