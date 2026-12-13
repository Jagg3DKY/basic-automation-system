"""Rooms: the top of the location chain. Every item ultimately lives in a room."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Owner(Enum):
    KYRAN = "Kyran"
    DYLAN = "Dylan"
    GENERAL = "General"


@dataclass(frozen=True)
class Room:
    name: str  # primary key
    owner: Owner
    length: float  # DECISION (vetoable): feet
    width: float
    height: float

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Room name cannot be empty")
        for label, value in (("length", self.length), ("width", self.width), ("height", self.height)):
            if value <= 0:
                raise ValueError(f"Room '{self.name}': {label} must be positive, got {value}")
