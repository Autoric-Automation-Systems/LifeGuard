"""LifeGuard: simulador local de alertas para piscina."""

from .domain import Person, PoolRegion, UnderwaterMonitor
from .integrations import trigger_home_assistant
from .storage import LocalStore, default_data_path
from .ui import LifeGuardApp

__all__ = [
    "Person",
    "PoolRegion",
    "UnderwaterMonitor",
    "LocalStore",
    "default_data_path",
    "trigger_home_assistant",
    "LifeGuardApp",
]
