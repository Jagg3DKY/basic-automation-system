"""Item: the base class for everything in the inventory."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from .room import Room
    from .storage_system import StorageSystem

MAX_NESTING = 20  # guards against a storage system accidentally placed inside itself


@dataclass(frozen=True)
class Item:
    name: str  # primary key
    location: Optional["StorageSystem"] = None  # the storage system this item sits in
    owned: bool = False

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Item name cannot be empty")

    def get_room(self) -> Optional["Room"]:
        """Follow location upward until a storage system with a room is found."""
        current = self.location
        for _ in range(MAX_NESTING):
            if current is None:
                return None
            if current.room is not None:
                return current.room
            current = current.location
        raise RuntimeError(f"Location chain for '{self.name}' is too deep or circular")
