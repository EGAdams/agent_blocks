"""Strict request and header validation shared by the ADW and mailbox helper."""
import re
from email.errors import HeaderParseError
from email.headerregistry import Address

DAD_HOST = "dadscomputer"
DAD_SENDER = "dad-chatgpt-bridge"
READS = frozenset({"list", "search", "read", "status"})
WRITES = frozenset({"draft", "reply", "send"})
FIELDS = {
    "list": set(), "search": {"query"}, "read": {"message_id"},
    "status": {"draft_id"}, "resolve": {"recipient"}, "draft": {"to", "subject", "body"},
    "reply": {"message_id", "body"}, "send": {"draft_id", "approval_token", "confirm"},
}
BODY_LIMIT = 6000


class MailError(Exception):
    """Only fixed, user-facing diagnostic strings may be passed here."""


def address(value: str) -> str:
    try:
        result = Address(addr_spec=value)
        if result.addr_spec != value or not result.username or "." not in result.domain or not value.isascii():
            raise ValueError
    except (ValueError, IndexError, HeaderParseError):
        raise MailError("Use one complete email address, without a display name.") from None
    return value


def request(raw: object, operation: str, *, allow_note: bool = False, allow_contacts: bool = False) -> dict:
    if not isinstance(raw, dict) or not isinstance(raw.get("email"), str):
        raise MailError("Choose a Dad Email operation.")
    action = raw["email"]
    reads = READS | {"resolve"} if allow_contacts else READS
    if action not in (reads if operation == "inspect" else WRITES if operation == "implement" else ()):
        raise MailError("This email action is not allowed in the requested operation.")
    fields = set(raw) - {"email"}
    extra = {"note_id"} if allow_note and action in {"draft", "reply"} else set()
    if not FIELDS[action] <= fields <= FIELDS[action] | extra:
        raise MailError("The email request has missing or unsupported fields.")
    for key in fields - {"confirm"}:
        value = raw[key]
        if not isinstance(value, str) or len(value) > BODY_LIMIT or "\x00" in value:
            raise MailError("The email request has invalid text or exceeds the size limit.")
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise MailError("The email request contains invalid characters.") from None
    for key in fields - {"body", "confirm"}:
        if not raw[key].strip() or any(ord(char) < 32 or ord(char) == 127 for char in raw[key]):
            raise MailError("An email field is blank or contains a control character.")
    if "to" in raw:
        if not allow_contacts:
            address(raw["to"])
        if len(raw["to"]) > 254 or len(raw["subject"]) > 200:
            raise MailError("Use an email address up to 254 characters and a subject up to 200 characters.")
    if "query" in raw and len(raw["query"]) > 150:
        raise MailError("Keep the inbox search under 151 characters.")
    if "body" in raw and not raw["body"].strip() and "note_id" not in raw:
        raise MailError("Dictate a message or choose a sermon note.")
    for key, pattern in {
        "message_id": r"[1-9][0-9]{0,9}:[1-9][0-9]{0,9}",
        "note_id": r"[0-9]{8}-[0-9]{6}-[0-9a-f]{4}",
        "draft_id": r"[0-9a-f]{32}",
        "approval_token": r"[A-Za-z0-9_-]{43}",
    }.items():
        if key in raw and not re.fullmatch(pattern, raw[key]):
            raise MailError("Use the original identifier returned by Dad Email or Dad Notes.")
    if action == "send" and raw["confirm"] is not True:
        raise MailError("Ask Dad to approve this exact draft before sending.")
    return dict(raw)
