"""OmapsPromptChecker: code, not a model, decides whether a draft is a usable OMAPS prompt."""
from __future__ import annotations

import re

from .models import DraftedPrompt

HEADINGS = ( "## 1. Objective", "## 2. Existing System and Context", "## 3. Investigate Before Designing",
             "## 4. Engineering Requirements", "## 5. Operating Mode", "## 6. Acceptance Criteria",
             "## 7. Final Report" )
OTHER_MODE = { "DESIGN ONLY": "IMPLEMENT", "IMPLEMENT": "DESIGN ONLY" }
TEMPLATE_BLANK = re.compile( r"<[A-Z][A-Z /,-]{5,}>|\[[A-Z][A-Z /,-]{5,}\]" )   # an unfilled <TASK NAME> or [TASK NAME]


class OmapsPromptChecker:
    """Implements IPromptChecker."""

    def problems( self, drafted: DraftedPrompt, requested_mode: str ) -> list[ str ]:
        found: list[ str ] = []
        text = drafted.prompt
        if not text.lstrip().startswith( "# On-Machine Agent Task:" ):
            found.append( "the prompt does not start with '# On-Machine Agent Task:'" )
        position = -1
        for heading in HEADINGS:
            at = text.find( heading )
            if at < 0:
                found.append( f"missing heading '{ heading }'" )
            elif at < position:
                found.append( f"heading '{ heading }' is out of order" )
            else:
                position = at
        if requested_mode and drafted.mode != requested_mode:
            found.append( f"the person asked for { requested_mode } but the prompt is { drafted.mode }" )
        found += self._mode_problems( text, drafted.mode )
        if TEMPLATE_BLANK.search( text ):
            found.append( "a template blank was left unfilled" )
        return found

    @staticmethod
    def _mode_problems( text: str, mode: str ) -> list[ str ]:
        start = text.find( "## 5. Operating Mode" )
        if start < 0:
            return []
        end = text.find( "\n## ", start + 1 )
        section = text[ start:end if end > 0 else len( text )]
        found = []
        if mode not in section:
            found.append( f"section 5 does not name { mode }" )
        if OTHER_MODE[ mode ] in section:
            found.append( f"section 5 still describes { OTHER_MODE[ mode ]}; a prompt carries one mode" )
        return found
