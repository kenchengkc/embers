from unittest import TestCase

from tracking import Inventory


class InventoryTests(TestCase):
    def test_majority_after_three_observations(self):
        inventory = Inventory()
        self.assertIsNone(inventory.observe(7, "chair"))
        self.assertIsNone(inventory.observe(7, "sofa"))
        self.assertEqual(inventory.observe(7, "chair"), ("chair", 1))
        for _ in range(4):
            self.assertEqual(inventory.observe(7, "sofa"), ("chair", 1))
        self.assertEqual(inventory.counts, {"chair": 1})

    def test_confirmation_order_is_independent_of_track_id(self):
        inventory = Inventory()
        for track_id in (9, 3):
            for _ in range(3):
                inventory.observe(track_id, "lamp")
        self.assertEqual(inventory.confirmed, {9: ("lamp", 1), 3: ("lamp", 2)})

    def test_six_misses_reset_votes_without_double_counting(self):
        inventory = Inventory()
        for _ in range(2):
            inventory.observe(2, "lamp")
        for _ in range(5):
            inventory.finish_frame(set())
        self.assertEqual(inventory.observe(2, "lamp"), ("lamp", 1))
        for _ in range(6):
            inventory.finish_frame(set())
        self.assertNotIn(2, inventory.active)
        self.assertIsNone(inventory.observe(2, "lamp"))
        self.assertIsNone(inventory.observe(2, "lamp"))
        self.assertEqual(inventory.observe(2, "lamp"), ("lamp", 1))
        self.assertEqual(inventory.counts["lamp"], 1)
