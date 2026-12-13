"""StorageSystem: an Item that holds other items (fridge, pantry, bin, closet).

Because it is itself an Item, it can sit inside another StorageSystem
(Bin 3 inside the Hall Closet, Shelf 1A inside the Pantry). Only the
outermost one needs a room.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .item import Item
from .room import Room


@dataclass(frozen=True)
class StorageSystem(Item):
    room: Optional[Room] = None

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.room is None and self.location is None:
            raise ValueError(
                f"Storage system '{self.name}' needs a room, or a location inside another storage system"
            )
