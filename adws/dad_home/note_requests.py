"""Validated lifecycle requests; no filesystem paths or cross-machine targets."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .models import NOTE_ID


class NoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["save", "list", "read", "append", "trash", "restore"] = "save"
    note_id: str | None = Field(default=None, pattern=NOTE_ID)
    title: str = Field(default="Untitled", max_length=200)
    text: str = Field(default="", max_length=500_000)
    expected_revision: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def complete(self):
        if self.action in ("read", "append", "trash", "restore") and not self.note_id:
            raise ValueError("note_id is required")
        if self.action in ("append", "trash") and not self.expected_revision:
            raise ValueError("read the note and provide expected_revision")
        if self.action == "append" and not self.text:
            raise ValueError("text is required for append")
        return self
