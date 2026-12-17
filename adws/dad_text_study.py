"""Display text supplied by Dad's authenticated Bridge on the shared tty1 pager."""
import argparse
import base64
import binascii
import fcntl
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from typing import Annotated, Literal
import unicodedata
from uuid import uuid4

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, HttpUrl, ValidationError

from dad_pty_demo import CLEAR, console_login, open_console, write_console
from dad_todo_pager import frame_bytes, render, require_private_session, save_json


def printable_text(value: str) -> str:
    if not value.strip() or any(not char.isprintable() and char != "\n" for char in value):
        raise ValueError("supply printable text with LF line breaks")
    return value


Text = Annotated[str, AfterValidator(printable_text)]


def reference_key(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value).casefold()
    match = re.fullmatch(r"\s*([1-3]?\s*[^\W\d_][^\d:]*?)\s*([0-9]+)\s*:\s*([0-9]+)\s*", normalized)
    if not match or not int(match[2]) or not int(match[3]):
        raise ValueError("supply one verse per entry as Full Book Name chapter:verse")
    book = "".join(char for char in match[1] if char.isalnum())
    return f"{book}:{int(match[2])}:{int(match[3])}"


def single_line(value: str) -> str:
    if "\n" in value or " · " in value:
        raise ValueError("use a single line without heading separators")
    return value


Heading = Annotated[Text, AfterValidator(single_line)]


def valid_reference(value: str) -> str:
    reference_key(value)
    return value


class Verse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference: Annotated[Text, AfterValidator(valid_reference)]
    text: Text
    match: Literal["direct keyword", "related concept"]
    context: Text
    source: HttpUrl


class Study(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: Heading
    translation: Heading = "KJV"
    label: Text | None = None
    verses: list[Verse] = Field(min_length=1)

    def display(self) -> str:
        sections = [f"Bible study · {self.topic} · {self.translation}"]
        if self.label:
            sections.append(self.label)
        sections.extend(
            f"{verse.reference} ({self.translation}) · {verse.match}\n"
            f"{verse.text}\n{verse.context}"
            for verse in self.verses
        )
        return "\n\n".join(sections)

    def new_verses(self, references: list[str]) -> "Study":
        seen = {reference_key(reference) for reference in references}
        verses = []
        for verse in self.verses:
            key = reference_key(verse.reference)
            if key not in seen:
                seen.add(key)
                verses.append(verse)
        return self.model_copy(update={"verses": verses})


class StudyAppend(Study):
    study_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    translation: Heading


JEALOUSY_FOLDER = "jealousy_and_envy"


def topic_folder(topic: str) -> str:
    name = " ".join(unicodedata.normalize("NFKC", topic).split())
    if not 0 < len(name) <= 100 or not all(
        char.isalnum() or char in " -_’'" for char in name
    ):
        raise ValueError("use a topic name made of words, numbers, spaces or hyphens")
    if name.casefold() in ("jealousy", "jealousy and envy", JEALOUSY_FOLDER):
        return JEALOUSY_FOLDER
    return name.title()


def saved_references(text: str, translation: str) -> list[str]:
    pattern = rf"^([^\n]+) \({re.escape(translation)}\) · (?:direct keyword|related concept)$"
    return re.findall(pattern, text, re.MULTILINE)


def save_study(root: Path, study: Study) -> Path:
    directory = root / topic_folder(study.topic)
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    require_private_session(directory)
    path = directory / "study.txt"
    with (directory / ".study.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        previous = path.read_text(encoding="utf-8") if path.exists() else ""
        batch = study.new_verses(saved_references(previous, study.translation))
        if batch.verses:
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=directory, delete=False) as pending:
                pending_path = Path(pending.name)
                try:
                    pending.write(previous.rstrip("\n") + "\n\n" if previous else "")
                    pending.write(batch.display() + "\n")
                    pending.close()
                    pending_path.replace(path)
                finally:
                    pending_path.unlink(missing_ok=True)
    return path


def reopen_study(root: Path, topic: str) -> tuple[list[str], dict]:
    folder = topic_folder(topic)
    text = printable_text((root / folder / "study.txt").read_text(encoding="utf-8"))
    sections = re.split(r"\n\n(?=Bible study · )", text.rstrip("\n"))
    _, active_topic, translation = sections[-1].split("\n", 1)[0].split(" · ", 2)
    return sections, {"study_id": uuid4().hex, "topic": active_topic,
                      "translation": translation, "references": saved_references(text, translation)}


def study_frame(source: str | list[str], size: os.terminal_size, page: int) -> dict:
    return render(source, size, page, final_prompt='End of study · Say “Back” or “Exit”')


def run(
    session: Path, action: str, source: Study | str | None = None, *,
    open_new: bool = False, studies: Path | None = None,
) -> dict:
    # Same local ownership boundary as Dad's to-do readback. The two
    # pagers never share a session or update each other's snapshots.
    if action in ("show", "open"):
        session.mkdir(mode=0o700, exist_ok=True)
    require_private_session(session)
    state_path = session / "study.json"
    if action == "snapshot":
        previous = json.loads(state_path.read_text())
        return {**previous["screen"], **previous.get("study", {})}

    with (session / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        page = 1
        study = {}
        added = 0
        if action == "open":
            if studies is None or not isinstance(source, str):
                raise ValueError("open requires a saved topic")
            sections, study = reopen_study(studies, source)
        elif action == "show":
            if isinstance(source, Study):
                source = source.new_verses([])
                if studies is not None:
                    save_study(studies, source)
                study = {"study_id": uuid4().hex, "topic": source.topic,
                         "translation": source.translation,
                         "references": [verse.reference for verse in source.verses]}
                source = source.display()
            sections = [source]
        else:
            previous = json.loads(state_path.read_text())
            if previous["screen"].get("closed"):
                raise ValueError("the study has ended")
            page = previous["screen"]["page"] + {"next": 1, "back": -1}.get(action, 0)
            sections = previous.get("sections") or [previous["source"]]
            study = previous.get("study", {})
            if action == "append":
                if not isinstance(source, StudyAppend) or source.study_id != study.get("study_id"):
                    raise ValueError("append requires the active structured study ID from snapshot")
                if (source.topic, source.translation) != (study["topic"], study["translation"]):
                    raise ValueError("append must keep the active study topic and translation")
                batch = source.new_verses(study["references"])
                added = len(batch.verses)
                if not added:
                    return {**previous["screen"], **study, "added": 0}
                if studies is not None:
                    save_study(studies, batch)
                study["references"].extend(verse.reference for verse in batch.verses)
                sections = [*sections, batch.display()]

        login = console_login()
        with open_console() as fd:
            if action == "exit":
                screen = {"closed": True, "frame": []}
                write_console(fd, login, CLEAR)
                sections = []
                study = {}
            else:
                size = os.get_terminal_size(fd)
                if open_new:
                    page = study_frame(sections[:-1], size, 1)["pages"] + 1
                screen = study_frame(sections, size, page)
                write_console(fd, login, frame_bytes(screen))
        save_json(state_path, {"sections": sections, "study": study, "screen": screen})
    return {**screen, **study, **({"added": added} if action == "append" else {})}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("show", "save", "open", "append", "next", "back", "exit", "snapshot"))
    parser.add_argument("--topic", help="saved topic to open")
    parser.add_argument("--text", action="store_true", help="read plain text instead of study JSON")
    parser.add_argument("--payload", help="base64-encoded UTF-8 input instead of stdin")
    parser.add_argument("--dry-run", action="store_true", help="render at 80×30 without a console or session")
    parser.add_argument("--page", type=int, help="page to preview with --dry-run")
    parser.add_argument("--open-new", action="store_true", help="open the first appended page")
    args = parser.parse_args()
    if (args.action == "open") != (args.topic is not None):
        parser.error("open requires --topic")
    supplies_text = args.action in ("show", "append", "save")
    if not supplies_text and (args.text or args.payload is not None):
        parser.error("input is accepted only with show, append or save")
    if (args.dry_run and args.action != "show") or (args.page is not None and not args.dry_run):
        parser.error("use show --dry-run to preview a page")
    if args.open_new and args.action != "append":
        parser.error("--open-new requires append")
    if args.text and args.action != "show":
        parser.error("plain text is accepted only with show")

    try:
        studies = Path.home() / "Studies"
        source = args.topic
        if supplies_text:
            raw = (
                base64.b64decode(args.payload, validate=True).decode("utf-8")
                if args.payload is not None else sys.stdin.read()
            )
            model = StudyAppend if args.action == "append" else Study
            source = printable_text(raw) if args.text else model.model_validate_json(raw)
        if args.dry_run:
            if isinstance(source, Study):
                source = source.new_verses([]).display()
            result = study_frame(source, os.terminal_size((80, 30)), args.page or 1)
        elif args.action == "save":
            result = {"saved": str(save_study(studies, source))}
        else:
            session = Path("/run/user") / str(os.geteuid()) / "dad-text-study"
            result = run(session, args.action, source, open_new=args.open_new, studies=studies)
    except ValidationError as error:
        # Validation errors can otherwise echo arbitrary untrusted input.
        parser.exit(2, f"Invalid study JSON ({error.error_count()} validation errors)\n")
    except (OSError, RuntimeError, ValueError, binascii.Error) as error:
        parser.exit(2, f"Study unavailable: {error}\n")
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
