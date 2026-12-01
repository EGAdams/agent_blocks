"""Resolve Dad's local contacts without consulting external address books."""
import json
from pathlib import Path

from .requests import MailError, address

ADDRESS_BOOK = Path.home() / ".config" / "dad-email" / "contacts.json"


def normalize(value: str) -> str:
    return " ".join(value.casefold().split())


def resolve(value: str) -> dict[str, str] | None:
    try:
        entries = json.loads(ADDRESS_BOOK.read_text(encoding="utf-8"))
        query = normalize(value)
        matches = [
            {"name": name, "address": address(entry["address"])}
            for name, entry in entries.items()
            if query == normalize(entry["address"])
            or any(query == normalize(alias) for alias in [name, *entry["aliases"]])
        ]
    except FileNotFoundError:
        return None
    except (OSError, ValueError, TypeError, AttributeError, KeyError, MailError):
        raise MailError("Dad's local address book is unavailable. Ask EG to check it.") from None
    if len(matches) > 1:
        raise MailError("More than one contact matches. Ask Dad which person he means or for the full address.")
    return matches[0] if matches else None
