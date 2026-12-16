from copy import deepcopy
import json
from pathlib import Path
import unittest

from warehouse.engine import Warehouse


ROOT = Path(__file__).resolve().parents[1]
LAYOUT = json.loads((ROOT / "examples/layout.json").read_text())
START = "2028-01-01T08:00:00"


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.w = Warehouse(LAYOUT)

    def cmd(self, action, at=START, **fields):
        return self.w.execute(dict(action=action, at=at, **fields))

    def receipt(self, rid="G1", lot="L1", qty=100, expiry="2028-05-01", at=START):
        return self.cmd("GRN", at, id=rid, sku="TEA", lot=lot, quantity=qty,
                        expiry=expiry, manufactured="2027-12-01")

    def order(self, oid, qty, at=START, **options):
        return self.cmd("ORDER", at, id=oid, lines=[{"sku": "TEA", "quantity": qty}], **options)

    def test_exact_quarantine_boundary(self):
        self.assertEqual(self.receipt(expiry="2028-01-31")[0]["bin"], "Q")

    def test_guarantee_before_fefo(self):
        self.receipt(expiry="2028-02-29")
        self.assertEqual(self.order("short", 1)["status"], "HELD")
        self.receipt("G2", "L2", expiry="2028-03-01")
        self.assertEqual(self.order("ok", 1)["picks"][0]["lot"], "L2")

    def test_equal_expiry_and_deadline(self):
        self.receipt()
        self.receipt("G2", "L2")
        self.assertEqual(self.order("O1", 200)["picks"][0]["bin"], "F")
        self.assertEqual(self.order("O2", 10, "2028-01-03T08:00:00")["picks"][0]["bin"], "F")
        self.assertEqual(self.w.orders["O1"]["status"], "EXPIRED")

    def test_exactly_twenty_and_locks(self):
        self.receipt()
        self.receipt("G2", "L2")
        self.order("pick", 80)
        self.cmd("CONFIRM", id="pick")
        self.assertEqual(self.w.stock["F", "G1"], 20)
        self.order("next", 20)
        self.order("locked", 90)
        self.cmd("CONFIRM", id="next")
        self.assertEqual(self.w.stock["R", "G2"], 90)
        self.assertEqual(self.w.stock["F", "G2"], 10)

    def test_leap_day(self):
        self.receipt(expiry="2028-03-07")
        leap = "2028-02-29T00:00:00"
        self.assertEqual(self.order("O1", 1, leap, min_days=0)["status"], "HELD")
        self.cmd("EOD", leap)
        self.assertEqual(self.w.stock["Q", "G1"], 100)

    def test_atomic_order_and_receipt(self):
        with self.assertRaises(ValueError):
            self.receipt(qty=305)
        self.assertFalse(self.w.receipts)
        self.receipt()
        self.assertEqual(self.order("O1", 101)["picks"], [])
        result = self.order("O2", 101, allow_short=True)
        self.assertEqual(result["shortages"][0]["quantity"], 1)
        self.assertEqual(result["picks"][0]["quantity"], 100)

    def test_counts_and_adjustment(self):
        self.receipt(qty=60)
        self.receipt("G2", qty=40)
        self.assertFalse(self.cmd("COUNT", bin="F", sku="TEA", quantity=98)["frozen"])
        self.assertTrue(self.cmd("COUNT", bin="F", sku="TEA", quantity=94)["frozen"])
        self.assertEqual(self.order("O1", 1)["status"], "HELD")
        self.cmd("ADJUST", bin="F", sku="TEA")
        self.assertEqual(self.w.stock["Q", "G1"], 54)
        self.assertEqual(self.w.stock["Q", "G2"], 40)

    def test_weight_and_whole_pallet(self):
        layout = deepcopy(LAYOUT)
        layout["skus"][0]["kg"] = 10
        layout["bins"][0]["kg"] = 400
        layout["bins"][1]["kg"] = 900
        self.w = Warehouse(layout)
        self.assertEqual(self.receipt(qty=45)[0]["bin"], "R")
        with self.assertRaises(ValueError):
            self.receipt("G2", qty=50)

    def test_fifo_slow(self):
        layout = deepcopy(LAYOUT)
        layout["skus"][0]["tracked"] = False
        self.w = Warehouse(layout)
        self.receipt(expiry=None)
        april = "2028-04-02T08:00:00"
        self.receipt("G2", "L2", expiry=None, at=april)
        self.assertEqual(self.order("O", 1, april)["picks"][0]["grn"], "G2")

    def test_serpentine(self):
        layout = deepcopy(LAYOUT)
        for bin_id, number in [("A", 2), ("Z", 3)]:
            layout["bins"].append(dict(layout["bins"][1], id=bin_id, number=number))
        self.w = Warehouse(layout)
        for i in range(4):
            self.receipt(str(i), str(i), qty=1)
        result = self.order("O", 4)
        self.assertEqual([r["bin"] for r in result["picks"]], ["F", "Z", "A", "R"])
        self.assertEqual(result["walked_aisles"], 2)
