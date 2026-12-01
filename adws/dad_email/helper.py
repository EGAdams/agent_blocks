"""Entry point installed outside the worker's writable checkout by EG."""
import getpass
import imaplib
import json
import os
from pathlib import Path
import pwd
import smtplib
import socket
import sqlite3
import ssl
import sys
import tempfile
import warnings

from .requests import DAD_HOST, MailError, request
from .service import EmailService
from .storage import SqliteDrafts
from .transport import HostGatorMailbox

HOME = Path("/var/lib/dad-email")
PASSWORD = HOME / "mailbox-password"


def safe_error(error: Exception) -> str:
    if isinstance(error, MailError):
        return str(error)
    if isinstance(error, ssl.SSLCertVerificationError):
        return "The mail server certificate did not verify. Ask EG to check the HostGator hostname and certificate."
    if isinstance(error, (TimeoutError, OSError, smtplib.SMTPException, imaplib.IMAP4.error)):
        return "The mail server connection failed. Check draft status before attempting another send."
    if isinstance(error, sqlite3.Error):
        return "Dad Email could not access its local records. Ask EG to check the draft database."
    return "Dad Email could not complete the request. Ask EG to check the service."


def configure() -> None:
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise MailError("EG must configure this password in a local interactive terminal.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        password = getpass.getpass("HostGator mailbox password: ")
        confirm = getpass.getpass("Repeat password: ")
    if not password or password != confirm or any(c in password for c in "\r\n\x00"):
        raise MailError("The passwords did not match or contained unsupported characters.")
    fd, name = tempfile.mkstemp(dir=HOME)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(password)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, PASSWORD)
    finally:
        Path(name).unlink(missing_ok=True)


def main() -> int:
    os.umask(0o077)
    try:
        if socket.gethostname().lower() != DAD_HOST or pwd.getpwuid(os.geteuid()).pw_name != "dadmail":
            raise MailError("Dad Email requires the dedicated mail account on Dad's computer.")
        command = sys.argv[1:]
        if command == ["configure"]:
            configure()
            result = {"summary": "Password configured."}
        elif command == ["check"]:
            HostGatorMailbox(PASSWORD).check()
            result = {"summary": "SMTP and IMAP sign-in verified. The inbox opened successfully."}
        elif command == ["run"]:
            payload = json.loads(sys.stdin.read(48_000))
            args = request(payload["request"], payload["operation"])
            result = EmailService(HostGatorMailbox(PASSWORD), SqliteDrafts(HOME / "drafts.sqlite3")).run(args)
        else:
            raise MailError("Use the installed Dad Email helper with a supported command.")
        print(json.dumps({"ok": True, **result}))
        return 0
    except Exception as error:
        print(json.dumps({"ok": False, "summary": safe_error(error)}))
        return 1


if __name__ == "__main__":
    sys.exit(main())
