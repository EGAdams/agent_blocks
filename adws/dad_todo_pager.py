"""Render the prepared Dad Home to-do list on tty1; never capture terminal input."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from dad_pty_demo import (
    CLEAR, console_login, display_margins, display_row_margins,
    format_display, open_console, write_console,
)


def render(
    source: str | list[str], size: os.terminal_size, page: int, advance: bool = False, *,
    final_prompt: str = "End of list",
) -> dict:
    columns, rows = size
    top, bottom = display_row_margins(rows)
    left, right = display_margins(columns)
    capacity = rows - top - bottom - 1
    if capacity < 1:
        raise ValueError("terminal needs room for content and a page prompt")
    pages = []
    for section in ([source] if isinstance(source, str) else source):
        wrapped = format_display(section.encode(), columns=columns).decode().splitlines()
        pages.extend(wrapped[start:start + capacity] for start in range(0, len(wrapped), capacity))
    total = len(pages) or 1
    page = max(1, min(page + advance, total))
    prompt = f'Page {page}/{total} · ' + ('Say “More”' if page < total else final_prompt)
    if len(prompt) > columns - left - right:
        raise ValueError("terminal is too narrow for the page prompt")
    content = pages[page - 1] if pages else []
    frame = [""] * top + content + [""] * (capacity - len(content))
    frame += [" " * left + prompt] + [""] * bottom
    return {"page": page, "pages": total, "prompt": prompt,
            "columns": columns, "rows": rows, "frame": frame}


def require_private_session(session: Path) -> None:
    directory = session.lstat()
    if not session.is_dir() or session.is_symlink():
        raise PermissionError("pager session must be a regular directory")
    if directory.st_uid != os.geteuid() or directory.st_mode & 0o077:
        raise PermissionError("pager session must be private to its owner")


def frame_bytes(frame: dict) -> bytes:
    # Clear supplies the blank bottom rows without scrolling the frame.
    return CLEAR + "\r\n".join(frame["frame"]).rstrip("\r\n").encode()


def save_json(path: Path, value: dict) -> None:
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as pending:
        json.dump(value, pending, ensure_ascii=False)
        pending.write("\n")
    Path(pending.name).replace(path)


def main(session: Path, action: str) -> None:
    require_private_session(session)
    snapshot = session / "screen.json"
    if action == "snapshot":
        sys.stdout.write(snapshot.read_text())
        return

    with (session / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = snapshot if snapshot.exists() else session / "page"
        page = json.loads(state.read_text())
        if isinstance(page, dict):
            page = page["page"]
        if action == "first":
            page = 1
        login = console_login()
        with open_console() as fd:
            size = os.get_terminal_size(fd)
            frame = render((session / "todo.txt").read_text(), size, page, action == "next")
            count = write_console(fd, login, frame_bytes(frame))
        save_json(snapshot, frame)
    print(f'{frame["prompt"]} | tty1 accepted {count} bytes | login {login}')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("session", type=Path)
    parser.add_argument("action", choices=("first", "redraw", "next", "snapshot"))
    args = parser.parse_args()
    main(args.session, args.action)
