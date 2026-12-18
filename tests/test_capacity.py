import unittest

from warehouse.capacity import units_to_place


class PalletTests(unittest.TestCase):
    def test_split_boundaries(self):
        for pallet, space, placed in [(45, 40, 0), (50, 40, 40), (40, 40, 40), (45, 0, 0)]:
            with self.subTest(pallet=pallet, space=space):
                self.assertEqual(units_to_place(pallet, space), placed)
