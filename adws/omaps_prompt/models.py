"""Values that cross the prompt writer's boundaries."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Mode = Literal[ "DESIGN ONLY", "IMPLEMENT" ]
MAX_TEXT = 20000


class DraftedPrompt( BaseModel ):
    """What the writer model returns: one prompt, its mode, and what it could not decide."""
    model_config = ConfigDict( extra="ignore" )
    mode:           Mode
    task_name:      str = Field( min_length=1, max_length=120 )
    prompt:         str = Field( min_length=1 )
    open_questions: list[ str ] = Field( default_factory=list )
