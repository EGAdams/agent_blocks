"""RegexSecretScreen: stop a pasted secret before it reaches a model or a log.

Narrower than the ChatGPT relay's guard on purpose: a prompt writer's input legitimately says
"token", "password reset" or "API key" when describing work. It refuses only text that looks
like a secret's value, and it never repeats what it found.
"""
from __future__ import annotations

import re

PATTERNS: dict[ str, re.Pattern[ str ]] = {
    "a private key": re.compile( r"-----BEGIN [A-Z ]*PRIVATE KEY-----" ),
    "an API key": re.compile( r"\b(?:sk|pk|rk|gsk|ghp|gho|xox[abp])[-_][A-Za-z0-9_-]{16,}" ),
    "an AWS access key": re.compile( r"\bAKIA[0-9A-Z]{16}\b" ),
    "a secret assigned a value": re.compile(
        r"(?i)\b(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key)\b\s*[:=]\s*[\"']?[^\s\"']{8,}" ),
    "a card or social security number": re.compile( r"\b(?:\d{3}-\d{2}-\d{4}|(?:\d[ -]?){15}\d)\b" ),
}


class RegexSecretScreen:
    """Implements ISecretScreen."""

    def find( self, text: str ) -> str | None:
        for kind, pattern in PATTERNS.items():
            if pattern.search( text ):
                return f"the text seems to contain { kind }; say where it is kept, never its value"
        return None
