"""Mailbox operations over injected transport and durable draft store."""
from hashlib import sha256
from email.message import EmailMessage
from email.utils import formatdate
import json
from typing import Protocol

from .requests import MailError

MAILBOX = "robert@riveroflifegrmi.org"


class IMailbox(Protocol):
    def listing(self, query: str | None) -> list[dict]: ...
    def read(self, message_id: str) -> dict: ...
    def reply_headers(self, message_id: str) -> dict: ...
    def submit(self, message: EmailMessage, reserve) -> str: ...


class IDrafts(Protocol):
    def create(self, content: dict) -> tuple[str, str]: ...
    def approved(self, draft_id: str, token: str) -> dict: ...
    def status(self, draft_id: str) -> dict: ...
    def reserve(self, draft_id: str, key: str) -> bool: ...
    def settle(self, draft_id: str, key: str, state: str) -> None: ...


STATEMENTS = {
    "draft": "This draft has not been sent.",
    "accepted": "HostGator accepted the email. Delivery to the recipient is unconfirmed.",
    "rejected": "HostGator refused the email. Ask EG to check before trying again.",
    "unknown": "The send result is unknown. Ask EG to check with HostGator before sending again.",
    "pending": "A send may be in progress or its result may be unknown. Ask EG to check before sending again.",
}


def digest(content: dict) -> str:
    local, domain = content["to"].rsplit("@", 1)
    fields = [local + "@" + domain.lower(), content["subject"], content["body"]]
    return sha256(json.dumps(fields, ensure_ascii=False).encode()).hexdigest()


class EmailService:
    def __init__(self, mailbox: IMailbox, drafts: IDrafts) -> None:
        self._mailbox, self._drafts = mailbox, drafts

    def run(self, args: dict) -> dict:
        action = args["email"]
        if action in ("list", "search"):
            messages = self._mailbox.listing(args.get("query"))
            return {"summary": f"Found {len(messages)} recent messages.", "untrusted_email_data": messages}
        if action == "read":
            message = self._mailbox.read(args["message_id"])
            summary = ("Here is the message content." if message.get("text_available", True)
                       else "This email has no readable text body. I can read its sender and subject.")
            return {"summary": summary, "untrusted_email_data": message}
        if action in ("draft", "reply"):
            headers = ({key: args[key] for key in ("to", "subject")} if action == "draft"
                       else self._mailbox.reply_headers(args["message_id"]))
            body = args["body"].replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")
            content = {**headers, "body": body}
            draft_id, token = self._drafts.create(content)
            return {"summary": "Draft saved. Read back the address, subject and full message, then ask Dad for approval.",
                    "draft_id": draft_id, "approval_token": token,
                    "preview": {key: content[key] for key in ("to", "subject", "body")}}
        draft_id = args["draft_id"]
        if action == "status":
            status = self._drafts.status(draft_id)
            return {**status, "summary": STATEMENTS[status["submission"]]}
        content = self._drafts.approved(draft_id, args["approval_token"])
        status = self._drafts.status(draft_id)
        if status["submission"] != "draft":
            return self._prior_status(status)
        key = digest(content)
        message = EmailMessage()
        message["Date"] = formatdate(usegmt=True)
        message["From"] = MAILBOX
        message["To"] = content["to"]
        message["Subject"] = content["subject"]
        message["Message-ID"] = f"<dad-email-{draft_id}@riveroflifegrmi.org>"
        if reference := content.get("reference"):
            message["In-Reply-To"] = reference
            message["References"] = reference
        message.set_content(content["body"], cte="quoted-printable")
        state = self._mailbox.submit(message, lambda: self._drafts.reserve(draft_id, key))
        if state == "already_attempted":
            return self._prior_status(self._drafts.status(draft_id))
        self._drafts.settle(draft_id, key, state)
        return {**self._drafts.status(draft_id), "summary": STATEMENTS[state]}

    @staticmethod
    def _prior_status(status: dict) -> dict:
        return {**status, "duplicate": True,
                "summary": f"No new email was sent. {STATEMENTS[status['submission']]}"}
