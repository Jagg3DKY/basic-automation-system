"""Recipe Book entries, owned by the Chef."""
from __future__ import annotations

from dataclasses import dataclass

from .food import Food


@dataclass(frozen=True)
class Ingredient:
    food: Food
    measure: float  # unit not modeled yet (open decision)

    def __post_init__(self) -> None:
        if self.measure <= 0:
            raise ValueError(f"Measure for '{self.food.name}' must be positive, got {self.measure}")


@dataclass(frozen=True)
class Recipe:
    name: str  # primary key
    ingredients: tuple[Ingredient, ...]  # the 2 x n list: (Food, measure)
    prep_time: int  # DECISION (vetoable): minutes. Everything before cooking, incl. brining
    cook_time: int
    serving_time: int  # everything after cooking
    servings: int  # number of people it feeds
    notes: str = ""  # macros + cuisine for now; format TBD

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Recipe name cannot be empty")
        if not self.ingredients:
            raise ValueError(f"Recipe '{self.name}' needs at least one ingredient")
        for label, value in (("prep_time", self.prep_time), ("cook_time", self.cook_time),
                             ("serving_time", self.serving_time)):
            if value < 0:
                raise ValueError(f"Recipe '{self.name}': {label} cannot be negative")
        if self.servings < 1:
            raise ValueError(f"Recipe '{self.name}': servings must be at least 1")

    @property
    def total_time(self) -> int:
        return self.prep_time + self.cook_time + self.serving_time

    def missing_ingredients(self) -> list[Food]:
        """Foods this recipe needs that we don't currently own -> the shopping list."""
        return [ing.food for ing in self.ingredients if not ing.food.owned]
