import unittest

from warehouse.cycle_count import should_freeze_bin


class CountTests(unittest.TestCase):
    def test_thresholds(self):
        for recorded, counted, frozen in [(100, 98, False), (100, 97, True),
                                         (500, 495, False), (500, 506, True)]:
            with self.subTest(recorded=recorded, counted=counted):
                self.assertEqual(should_freeze_bin(recorded, counted), frozen)
