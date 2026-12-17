"""Fixed local reads. Optional Pi extracts keywords from an explicit spoken description only."""
import json
import os
from pathlib import Path
import stat
import time

from ..models import Envelope, TaskResult
from ..ports import ITaskExecutor
from .pi_coding_agent import PiCodingAgentExecutor


class ShioriPi( PiCodingAgentExecutor ):
    def argv( self, prompt: str ) -> list[ str ]:
        return [ self._binary, "-p", "--mode", "json", "--no-session", "--no-extensions", "--no-skills",
                 "--no-context-files", "--no-prompt-templates", "--offline", "--no-tools",
                 "--model", self._model, "--append-system-prompt",
                 "You are Shiori. Return only a few search keywords from the description, under 100 characters.",
                 prompt ]

    def _prompt( self, envelope: Envelope ) -> str:
        return envelope.text


class ShioriLogin:
    """Owner-issued short-lived access only. No credential export or automatic renewal."""

    def __init__( self, path: Path, provider: str ) -> None:
        self.path, self.provider = path, provider

    def seconds_left( self ) -> float:
        try:
            info = self.path.lstat()
            if not stat.S_ISREG( info.st_mode ) or info.st_mode & 0o077 or info.st_uid != os.geteuid():
                return 0
            data = json.loads( self.path.read_text() )
            if list( data ) != [ self.provider ]:
                return 0
            entry = data[ self.provider ]
            if set( entry ) - { "type", "access", "expires", "accountId" } or not entry.get( "access" ):
                return 0
            return float( entry[ "expires" ] ) / 1000 - time.time()
        except ( OSError, ValueError, TypeError, KeyError, AttributeError ):
            return 0

    def write_jail_copy( self, destination: Path ) -> None:
        raise PermissionError( "Shiori credentials cannot be copied" )

    def refresh( self ) -> None:
        pass


class ShioriOperations:
    performer = "shiori"

    def __init__( self, local: ITaskExecutor, pi: ITaskExecutor ) -> None:
        self.local, self.pi = local, pi

    async def execute( self, envelope: Envelope ) -> TaskResult:
        if envelope.sender != "dad-chatgpt-bridge" or envelope.task_type != "inspect":
            return TaskResult( ok=False, text="Shiori requires Dad's inspect lane.", performer="shiori" )
        if envelope.text.casefold().startswith( "remembered: " ):
            answer = await self.pi.execute( envelope )
            if not answer.ok or not 0 < len( answer.text.strip() ) <= 100:
                return TaskResult( ok=False, text="Pi lookup unavailable. Try find with keywords.", performer="shiori" )
            query = json.dumps({ "action": "search", "query": answer.text.strip() })
            envelope = envelope.model_copy( update={ "text": query })
        return await self.local.execute( envelope )
