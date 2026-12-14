"""Account selection for supervisor jobs. Each account runs on its enrolled host."""
from types import MappingProxyType
from typing import Literal

from pydantic import BaseModel, ConfigDict


class SupervisorProfile(BaseModel):
    model_config = ConfigDict(frozen=True)
    machine: Literal["SQMC", "R46", "DAD"]
    provider: Literal["claude", "codex"]


SUPERVISOR_PROFILES = MappingProxyType({
    "eg": SupervisorProfile(machine="SQMC", provider="claude"),
    "mom": SupervisorProfile(machine="R46", provider="claude"),
    "dad": SupervisorProfile(machine="DAD", provider="codex"),
})
