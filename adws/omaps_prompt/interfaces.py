"""What the prompt-writer phases depend on. Concretes are named only in the ADW's build_application()."""
from __future__ import annotations

from typing import Protocol

from .models import DraftedPrompt


class ISecretScreen( Protocol ):
    def find( self, text: str ) -> str | None:
        """A reason naming the kind of secret the text seems to hold, never its value; None when clean."""
        ...


class IPromptDrafter( Protocol ):
    def draft( self, text: str, requested_mode: str ) -> DraftedPrompt: ...


class IPromptChecker( Protocol ):
    def problems( self, drafted: DraftedPrompt, requested_mode: str ) -> list[ str ]:
        """Why the draft is not a usable OMAPS prompt; empty when it is."""
        ...


class ICommandRunner( Protocol ):
    def run( self, argv: list[ str ], stdin: str ) -> tuple[ int, str, str ]:
        """Returns ( exit code, stdout, stderr )."""
        ...
