#!/usr/bin/env python3
"""Dad Email through Uncle Bob's Post Office."""
import argparse
import json
import socket
import subprocess
import sys

from dad_email.contacts import resolve
from dad_email.requests import DAD_HOST, DAD_SENDER, MailError, address, request
from dad_home.adw import run_steps
from dad_home.kit import build
from dad_home.operations import Step

HELPER = ("/usr/bin/sudo", "-n", "-u", "dadmail", "--", "/opt/dad-email/run_helper.py", "run")
CHECK = (*HELPER[:-1], "check")


def check_connectivity(_context: dict) -> str:
    """Authenticate and open INBOX read-only with the helper's fixed check command."""
    try:
        child = subprocess.run(CHECK, stdin=subprocess.DEVNULL, capture_output=True,
                               text=True, timeout=75, check=False, cwd="/")
        if not child.stdout or child.returncode not in (0, 1):
            raise MailError("Dad Email needs EG to install or enable the dedicated mailbox helper.")
        result = json.loads(child.stdout)
        if child.returncode != 0 or result.get("ok") is not True:
            raise MailError(result["summary"])
    except MailError:
        raise
    except (OSError, ValueError, KeyError, AttributeError, subprocess.TimeoutExpired):
        raise MailError("Dad Email could not complete the SMTP and IMAP sign-in check.") from None
    return "SMTP and IMAP sign-in verified. The inbox opened successfully."


def run_mail(context: dict) -> str:
    try:
        operation = context["args"]["operation"]
        args = request(json.loads(sys.stdin.read(48_000)), operation, allow_note=True, allow_contacts=True)
        recipient = None
        if args["email"] == "resolve":
            recipient = resolve(args["recipient"])
            if recipient is None:
                raise MailError("No matching contact. Ask Dad for the intended recipient or full email address.")
            context["data"]["recipient"] = recipient
            return "Dad Email resolved a local contact."
        if args["email"] == "draft":
            value = args["to"]
            recipient = resolve(value)
            if recipient:
                args["to"] = recipient["address"]
            elif "@" in value:
                address(value)
            else:
                raise MailError("No matching contact. Ask Dad for the intended recipient or full email address.")
        if note_id := args.pop("note_id", None):
            try:
                text = build().notes.read(note_id).text
            except (OSError, ValueError, KeyError):
                raise MailError("The sermon note was unavailable. Ask Dad Notes to list the notes again.") from None
            args["body"] = "\n\n".join(part for part in (args["body"], text) if part)
        args = request(args, operation)
        payload = {"request": args, "operation": operation}
        child = subprocess.run(HELPER, input=json.dumps(payload, ensure_ascii=False), capture_output=True,
                               text=True, timeout=75, check=False, cwd="/")
        if not child.stdout or child.returncode not in (0, 1):
            raise MailError("Dad Email needs EG to install or enable the dedicated mailbox helper.")
        result = json.loads(child.stdout)
        if not result.pop("ok"):
            raise MailError(result["summary"])
    except MailError:
        raise
    except Exception:
        raise MailError("Dad Email could not complete the request. Check draft status before trying to send again.") from None
    if recipient and "preview" in result:
        result["preview"]["recipient_name"] = recipient["name"]
        result["summary"] = "Draft saved. Read back the recipient name and address, subject and full message, then ask Dad for approval."
    context["data"].update(result)
    if args["email"] == "send" and result["submission"] != "accepted":
        raise MailError(result["summary"])
    return f"Dad Email processed {args['email']}."


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sender")
    parser.add_argument("--operation", choices=("inspect", "implement"))
    parser.add_argument("--check-connectivity", action="store_true")
    flags = parser.parse_args()
    if flags.check_connectivity and (flags.sender or flags.operation):
        parser.error("--check-connectivity is local and takes no task arguments")
    if flags.check_connectivity and socket.gethostname().lower() == DAD_HOST:
        answer = run_steps([Step("dad_email_connectivity", "Verify SMTP and IMAP sign-in", check_connectivity)], {})
        summary = ( "SMTP and IMAP sign-in verified. The inbox opened successfully."
                    if answer.ok else answer.line.removeprefix("MailError: ") )
        print(("DONE: " if answer.ok else "REFUSED: ") + json.dumps({"adw_id": answer.adw_id, "summary": summary}))
        return 0 if answer.ok else 1
    if socket.gethostname().lower() != DAD_HOST or flags.sender != DAD_SENDER or not flags.operation:
        print("REFUSED: Dad Email requires Dad's authenticated route on dadscomputer.")
        return 1
    result: dict = {}
    def execute(context: dict) -> str:
        context["data"] = result
        return run_mail(context)
    answer = run_steps([Step("dad_email", "Run the authorized mailbox operation", execute)],
                       {"operation": flags.operation})
    if not answer.ok and not result:
        result = {"summary": answer.line.removeprefix("MailError: ")}
    print(("DONE: " if answer.ok else "REFUSED: ") + json.dumps({"adw_id": answer.adw_id, **result}))
    return 0 if answer.ok else 1


if __name__ == "__main__":
    sys.exit(main())
