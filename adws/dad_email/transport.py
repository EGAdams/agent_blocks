"""TLS adapters for Dad's fixed HostGator mailbox."""
from contextlib import contextmanager, suppress
from email import policy
from email.message import EmailMessage
from email.parser import BytesParser
from html.parser import HTMLParser
from pathlib import Path
import imaplib
import re
import smtplib
import ssl

from .requests import MailError, address
from .service import MAILBOX

HOST = "mail.riveroflifegrmi.org"
MAX_MESSAGE = 512_000


class HtmlText(HTMLParser):
    """Extract text without loading links, images, or styles."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._hidden: str | None = None
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs) -> None:
        if not self._hidden:
            if tag in {"head", "style", "script", "template"}:
                self._hidden = tag
            elif tag in {"p", "br", "div", "li", "tr", "blockquote"}:
                self.parts.append("\n")

    def handle_endtag(self, tag) -> None:
        if tag == self._hidden:
            self._hidden = None

    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self.parts.append(data)


class HostGatorMailbox:
    def __init__(self, password_file: Path) -> None:
        self._password_file = password_file

    def _password(self) -> str:
        try:
            return self._password_file.read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            raise MailError("EG needs to configure Dad's mailbox password on Dad's computer.") from None

    @contextmanager
    def _smtp(self):
        password = self._password()
        client = smtplib.SMTP_SSL(HOST, 465, timeout=15, context=ssl.create_default_context())
        try:
            client.login(MAILBOX, password)
            yield client
        finally:
            with suppress(OSError):
                client.close()

    @contextmanager
    def _imap(self):
        password = self._password()
        with imaplib.IMAP4_SSL(HOST, 993, timeout=15, ssl_context=ssl.create_default_context()) as client:
            try:
                client.login(MAILBOX, password)
            except imaplib.IMAP4.error:
                raise MailError("IMAP sign-in failed. Ask EG to check the mailbox password.") from None
            yield client

    def check(self) -> None:
        try:
            with self._smtp():
                pass
        except smtplib.SMTPAuthenticationError:
            raise MailError("SMTP sign-in failed. Ask EG to check the mailbox password.") from None
        with self._imap() as client:
            self._select(client)

    @staticmethod
    def _select(client) -> str:
        status, _ = client.select("INBOX", readonly=True)
        _, values = client.response("UIDVALIDITY")
        if status != "OK" or not values or not re.fullmatch(rb"[1-9][0-9]{0,9}", values[-1] or b""):
            raise MailError("Dad's inbox could not be opened.")
        return values[-1].decode("ascii")

    @staticmethod
    def _fetch(client, uid: str, fields: str) -> list:
        status, data = client.uid("FETCH", uid, fields)
        if status != "OK" or not data or data == [None]:
            raise MailError("That email is unavailable. List the inbox again.")
        return data

    @classmethod
    def _message(cls, client, uid: str, *, headers_only: bool) -> EmailMessage:
        if not headers_only:
            size = cls._fetch(client, uid, "(RFC822.SIZE)")
            size_info = re.search(rb"RFC822\.SIZE ([0-9]+)", size[0] or b"")
            if not size_info or int(size_info[1]) > MAX_MESSAGE:
                raise MailError("That email is too large to read through voice.")
        fields = "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])" if headers_only else f"(BODY.PEEK[]<0.{MAX_MESSAGE}>)"
        data = cls._fetch(client, uid, fields)
        content = next((item[1] for item in data if isinstance(item, tuple)), None)
        if content is None:
            raise MailError("That email is unavailable. List the inbox again.")
        return BytesParser(policy=policy.default).parsebytes(content)

    @staticmethod
    def _headers(message: EmailMessage) -> dict:
        return {key.lower(): str(message.get(key, ""))[:300] for key in ("From", "Subject", "Date")}

    def listing(self, query: str | None) -> list[dict]:
        with self._imap() as client:
            version = self._select(client)
            if query is None:
                status, data = client.uid("SEARCH", None, "ALL")
            else:
                # A literal keeps every dictated character out of IMAP command syntax.
                client.literal = query.encode("utf-8")
                status, data = client.uid("SEARCH", "CHARSET", "UTF-8", "TEXT")
            if status != "OK":
                raise MailError("The inbox search failed. Try a different phrase.")
            uids = sorted({int(uid) for uid in (data[0] or b"").split()
                           if re.fullmatch(rb"[1-9][0-9]{0,9}", uid)}, reverse=True)[:10]
            return [{"message_id": f"{version}:{uid}",
                     **self._headers(self._message(client, str(uid), headers_only=True))} for uid in uids]

    def read(self, message_id: str) -> dict:
        version, uid = message_id.split(":")
        with self._imap() as client:
            if version != self._select(client):
                raise MailError("The inbox changed. List it again to get a current email identifier.")
            message = self._message(client, uid, headers_only=False)
        part = message.get_body(preferencelist=("plain", "html"))
        body = part.get_content(errors="replace") if part is not None else ""
        if part is not None and part.get_content_subtype() == "html":
            parser = HtmlText()
            parser.feed(body)
            parser.close()
            body = "".join(parser.parts).strip()
        return {**self._headers(message), "body": body[:6000], "shortened": len(body) > 6000,
                "text_available": part is not None}

    def reply_headers(self, message_id: str) -> dict:
        version, uid = message_id.split(":")
        with self._imap() as client:
            if version != self._select(client):
                raise MailError("The inbox changed. List it again to get a current email identifier.")
            data = self._fetch(client, uid, "(BODY.PEEK[HEADER.FIELDS (FROM REPLY-TO SUBJECT MESSAGE-ID)])")
        content = next((item[1] for item in data if isinstance(item, tuple)), None)
        if content is None:
            raise MailError("That email is unavailable. List the inbox again.")
        message = BytesParser(policy=policy.default).parsebytes(content)
        header = message.get("Reply-To") or message.get("From")
        recipients = getattr(header, "addresses", ()) if not getattr(header, "defects", ()) else ()
        if len(recipients) != 1:
            raise MailError("The reply address is unclear. Dictate a new email with the exact address.")
        subject = str(message.get("Subject", ""))[:194]
        reference = str(message.get("Message-ID", ""))
        return {"to": address(recipients[0].addr_spec),
                "subject": subject if subject.lower().startswith("re:") else f"Re: {subject}".strip(),
                "reference": reference if re.fullmatch(r"<[^<>\s@]+@[^<>\s@]+>", reference) and len(reference) <= 254 else ""}

    def submit(self, message: EmailMessage, reserve) -> str:
        """Reserve durably after login and before the first SMTP envelope command."""
        try:
            with self._smtp() as client:
                if not reserve():
                    return "already_attempted"
                try:
                    if client.send_message(message, from_addr=MAILBOX, to_addrs=[str(message["To"])]):
                        return "rejected"
                except (smtplib.SMTPRecipientsRefused, smtplib.SMTPSenderRefused):
                    return "rejected"
                except smtplib.SMTPDataError as error:
                    return "rejected" if 400 <= error.smtp_code < 600 else "unknown"
                except (OSError, smtplib.SMTPException):
                    return "unknown"
                return "accepted"
        except smtplib.SMTPAuthenticationError:
            raise MailError("SMTP sign-in failed. Ask EG to check the mailbox password.") from None
