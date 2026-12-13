"""The responsibility boundaries used by the coordinator (offline only)."""
from __future__ import annotations

from dataclasses import dataclass
from .models import Evidence

@dataclass(frozen=True)
class MigrationAdw:
    name: str
    responsibility: str
    forbidden: tuple[str, ...] = ("live data", "credentials", "service mutation", "network")

ADWS = (
    MigrationAdw("docker-inventory", "inventory binds, images, volumes, services and peak measurements"),
    MigrationAdw("docker-capacity", "independently measure capacity, peaks, margins and E: archive space"),
    MigrationAdw("docker-backup-rehearsal", "verify backup manifests and fixture restore/rehearsal"),
    MigrationAdw("docker-service-group", "stage exactly one service group behind an outage gate"),
    MigrationAdw("docker-validate-rollback", "validate health, fencing, rollback evidence and cutover readiness"),
)

def fixture_evidence(name: str, value: str) -> Evidence:
    return Evidence(name=name, value=value, source="offline-fixture")
