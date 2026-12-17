"""Offline-plannable Docker migration ADWs.

The package deliberately contains no host, Docker, SSH, or network adapter.
Live adapters can be added only after the fixture gates have been accepted.
"""

from .models import MigrationPlan, PhaseReport
from .coordinator import MigrationCoordinator

__all__ = ["MigrationCoordinator", "MigrationPlan", "PhaseReport"]
