"""Ponto de entrada compatível para iniciar o LifeGuard."""

import tkinter as tk

from lifeguard.domain import Person, PoolRegion, UnderwaterMonitor
from lifeguard.integrations import trigger_home_assistant
from lifeguard.storage import LocalStore, default_data_path
from lifeguard.ui import LifeGuardApp

__all__ = [
    "Person",
    "PoolRegion",
    "UnderwaterMonitor",
    "LocalStore",
    "default_data_path",
    "trigger_home_assistant",
    "LifeGuardApp",
    "main",
]


def main():
    root = tk.Tk()
    LifeGuardApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
