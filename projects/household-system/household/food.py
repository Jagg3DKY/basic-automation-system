"""Food: an Item that can be used as a recipe ingredient. No extra fields yet."""
from __future__ import annotations

from dataclasses import dataclass

from .item import Item


@dataclass(frozen=True)
class Food(Item):
    pass
