import unittest

from household import Food, Ingredient, Owner, Recipe, Room, StorageSystem


class HouseholdTests(unittest.TestCase):
    def setUp(self):
        self.kitchen = Room("Kitchen", Owner.GENERAL, 12.0, 10.0, 8.0)
        self.pantry = StorageSystem("Pantry", room=self.kitchen)
        self.shelf = StorageSystem("Pantry 1A", location=self.pantry)

    def test_get_room_follows_nesting(self):
        rice = Food("Rice", location=self.shelf, owned=True)
        self.assertEqual(rice.get_room(), self.kitchen)
        self.assertEqual(self.shelf.get_room(), self.kitchen)

    def test_item_without_location_has_no_room(self):
        self.assertIsNone(Food("Tahini").get_room())

    def test_storage_needs_room_or_location(self):
        with self.assertRaises(ValueError):
            StorageSystem("Floating bin")

    def test_total_time_is_sum(self):
        r = Recipe("X", (Ingredient(Food("Egg", owned=True), 2.0),), 10, 20, 5, 2)
        self.assertEqual(r.total_time, 35)

    def test_missing_ingredients(self):
        have, need = Food("Egg", owned=True), Food("Milk", owned=False)
        r = Recipe("X", (Ingredient(have, 2.0), Ingredient(need, 1.0)), 1, 1, 1, 1)
        self.assertEqual(r.missing_ingredients(), [need])

    def test_validation(self):
        with self.assertRaises(ValueError):
            Room("Bad", Owner.KYRAN, 0, 1, 1)
        with self.assertRaises(ValueError):
            Ingredient(Food("Egg"), 0)
        with self.assertRaises(ValueError):
            Recipe("X", (Ingredient(Food("Egg"), 1.0),), -1, 0, 0, 1)

    def test_objects_are_immutable(self):
        with self.assertRaises(Exception):
            self.kitchen.owner = Owner.DYLAN


if __name__ == "__main__":
    unittest.main()
