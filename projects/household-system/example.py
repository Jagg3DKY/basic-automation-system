"""A small walk-through of the model with made-up data."""
from household import Food, Ingredient, Owner, Recipe, Room, StorageSystem

kitchen = Room("Kitchen", Owner.GENERAL, length=12.0, width=10.0, height=8.0)

pantry = StorageSystem("Pantry", room=kitchen, owned=True)
shelf_1a = StorageSystem("Pantry 1A", location=pantry, owned=True)  # nested, no room needed
fridge = StorageSystem("Fridge", room=kitchen, owned=True)

olive_oil = Food("Olive oil", location=shelf_1a, owned=True)
chickpeas = Food("Chickpeas", location=shelf_1a, owned=True)
lemon = Food("Lemon", location=fridge, owned=False)
tahini = Food("Tahini", owned=False)  # not in the house yet, so no location

hummus = Recipe(
    name="Hummus",
    ingredients=(
        Ingredient(chickpeas, 2.0),
        Ingredient(tahini, 0.25),
        Ingredient(lemon, 1.0),
        Ingredient(olive_oil, 0.125),
    ),
    prep_time=10,
    cook_time=0,
    serving_time=5,
    servings=4,
    notes="Cuisine: Levantine",
)

print(f"Olive oil is in: {olive_oil.location.name}, room: {olive_oil.get_room().name}")
print(f"{hummus.name} takes {hummus.total_time} min and feeds {hummus.servings}")
print("Shopping list:", [f.name for f in hummus.missing_ingredients()])
