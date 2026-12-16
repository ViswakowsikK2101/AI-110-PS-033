"""Deterministic single-warehouse command processor."""
from collections import Counter
from copy import deepcopy
from datetime import date, datetime, timedelta
from decimal import Decimal

from .capacity import units_to_place
from .cycle_count import should_freeze_bin


def require(condition, message):
    if not condition:
        raise ValueError(message)


def integer(value, minimum=0):
    require(type(value) is int and value >= minimum, f"Expected integer >= {minimum}")
    return value


def indexed(rows):
    result = {}
    for row in rows:
        key = row["id"]
        require(isinstance(key, str) and key and key not in result, f"Invalid or duplicate ID {key}")
        result[key] = dict(row)
    return result


class Warehouse:
    def __init__(self, layout):
        self.bins = indexed(layout["bins"])
        self.skus = indexed(layout["skus"])
        zones = set(layout["zones"])
        for b in self.bins.values():
            integer(b["capacity"], 1)
            integer(b["aisle"])
            integer(b["number"])
            require(b["zone"] in zones and b["type"] in {"PICK_FACE", "RESERVE", "QUARANTINE"},
                    "Invalid bin zone or type")
            b["kg"] = min(Decimal(str(b["kg"])), Decimal(500))
            require(b["kg"] > 0 and b["temperature"], "Invalid bin weight or temperature")
        for sku in self.skus.values():
            sku["kg"] = Decimal(str(sku["kg"]))
            require(sku["kg"] > 0 and sku["home"] in zones and sku["temperature"]
                    and type(sku["tracked"]) is bool, "Invalid SKU")
        self.receipts = {}
        self.stock = Counter()  # (bin ID, GRN ID) -> physical units
        self.orders = {}
        self.frozen = {}
        self.counts = {}
        self.audit = []
        self.now = None

    def execute(self, command):
        now = datetime.fromisoformat(command["at"])
        require(now.tzinfo is None and (self.now is None or now >= self.now),
                "Expected chronological warehouse-local timestamps")
        self.now = now
        self.release_invalid()
        staged = deepcopy(self)
        handlers = {"GRN": staged.receive, "ORDER": staged.reserve, "CONFIRM": staged.pick,
                    "COUNT": staged.count, "ADJUST": staged.adjust, "EOD": staged.end_day,
                    "STOCK": staged.report, "AUDIT": staged.history}
        action = command["action"]
        require(action in handlers, f"Unknown action {action}")
        result = handlers[action](command)
        self.__dict__.update(staged.__dict__)
        return result

    def life(self, receipt):
        expiry = self.receipts[receipt]["expiry"]
        return (expiry - self.now.date()).days if expiry else None

    def rank(self, key):
        b, receipt = key
        r = self.receipts[receipt]
        slow = not r["expiry"] and (self.now.date() - r["received"].date()).days > 90
        return (slow, r["expiry"] or r["received"].date(), b, r["received"], receipt)

    def eligible(self, key, days):
        b, receipt = key
        life = self.life(receipt)
        return (b not in self.frozen and self.bins[b]["type"] != "QUARANTINE"
                and (life is None or (life > 7 and life >= days)))

    def release_invalid(self):
        for order in self.orders.values():
            if order["status"] != "RESERVED":
                continue
            if self.now >= order["until"]:
                order["status"] = "EXPIRED"
            elif any(not self.eligible(key, order["days"]) for key in order["locks"]):
                order["status"] = "HELD"

    def locked(self):
        total = Counter()
        for order in self.orders.values():
            if order["status"] == "RESERVED":
                total.update(order["locks"])
        return total

    def contents(self, bin_id):
        return [(r, q) for (b, r), q in self.stock.items() if b == bin_id and q]

    def space(self, bin_id, sku):
        b, s = self.bins[bin_id], self.skus[sku]
        if bin_id in self.frozen or b["temperature"] != s["temperature"]:
            return 0
        contents = self.contents(bin_id)
        skus = {self.receipts[r]["sku"] for r, _ in contents}
        if len(skus | {sku}) > 2:
            return 0
        weight = sum(self.skus[self.receipts[r]["sku"]]["kg"] * q for r, q in contents)
        return min(b["capacity"] - sum(q for _, q in contents), int((b["kg"] - weight) // s["kg"]))

    def move(self, receipt, qty, source, target, reason, ref):
        if source:
            require(self.stock[source, receipt] >= qty, "Insufficient stock")
            self.stock[source, receipt] -= qty
        if target:
            require(self.space(target, self.receipts[receipt]["sku"]) >= qty, "Bin cannot receive stock")
            self.stock[target, receipt] += qty
        self.audit.append(dict(at=self.now.isoformat(), sku=self.receipts[receipt]["sku"],
                               lot=self.receipts[receipt]["lot"], grn=receipt, quantity=qty,
                               source=source, target=target, reason=reason, reference=ref))

    def place(self, receipt, qty, quarantine, source=None, ref=None):
        r = self.receipts[receipt]
        candidates = []
        for bid, b in self.bins.items():
            if (b["type"] == "QUARANTINE") != quarantine or bid == source:
                continue
            contents = self.contents(bid)
            same = any(self.receipts[g]["sku"] == r["sku"] and self.receipts[g]["lot"] == r["lot"]
                       for g, _ in contents)
            if contents and not same and not quarantine:
                continue
            priority = 0 if same else 1 if b["zone"] == self.skus[r["sku"]]["home"] else 2
            candidates.append((priority, bid))
        rows = []
        for _, bid in sorted(candidates):
            free = self.space(bid, r["sku"])
            amount = min(qty, free) if source else units_to_place(qty, free)
            if amount:
                self.move(receipt, amount, source, bid, "QUARANTINE" if quarantine else "RECEIVE", ref or receipt)
                rows.append(dict(bin=bid, lot=r["lot"], quantity=amount))
                qty -= amount
            if not qty:
                return rows
        raise ValueError("Insufficient compatible bin capacity")

    def receive(self, c):
        rid, sku = c["id"], c["sku"]
        require(rid not in self.receipts and sku in self.skus and c["lot"], "Invalid GRN")
        made = date.fromisoformat(c["manufactured"])
        expiry = date.fromisoformat(c["expiry"]) if c.get("expiry") else None
        require(made <= self.now.date() and (expiry is None or made <= expiry), "Invalid lot dates")
        require(bool(expiry) == self.skus[sku]["tracked"], "Expiry tracking mismatch")
        for old in self.receipts.values():
            if (old["sku"], old["lot"]) == (sku, c["lot"]):
                require((made, expiry) == (old["made"], old["expiry"]), "Conflicting lot dates")
        self.receipts[rid] = dict(sku=sku, lot=c["lot"], expiry=expiry, made=made, received=self.now)
        return self.place(rid, integer(c["quantity"], 1), expiry is not None and self.life(rid) <= 30)

    def reserve(self, c):
        oid = c["id"]
        days = integer(c.get("min_days", 60))
        allow = c.get("allow_short", False)
        require(oid not in self.orders and c["lines"] and type(allow) is bool, "Invalid order")
        locks, unavailable = Counter(), self.locked()
        shortages = []
        for line in c["lines"]:
            sku, need = line["sku"], integer(line["quantity"], 1)
            require(sku in self.skus, "Unknown SKU")
            for key in sorted(self.stock, key=self.rank):
                if self.receipts[key[1]]["sku"] != sku or not self.eligible(key, days):
                    continue
                take = min(need, self.stock[key] - unavailable[key] - locks[key])
                if take:
                    locks[key] += take
                    need -= take
                if not need:
                    break
            if need:
                shortages.append(dict(sku=sku, quantity=need))
        status = "RESERVED" if locks and (allow or not shortages) else "HELD"
        self.orders[oid] = dict(status=status, locks=locks if status == "RESERVED" else Counter(),
                                days=days, until=self.now + timedelta(hours=48))
        return dict(order=oid, status=status, shortages=shortages, **self.route(self.orders[oid]["locks"]))

    def route(self, locks):
        aisles = sorted({self.bins[b]["aisle"] for b, _ in locks})
        direction = {a: (-1 if i % 2 else 1) for i, a in enumerate(aisles)}

        def route_key(key):
            b = self.bins[key[0]]
            return b["aisle"], direction[b["aisle"]] * b["number"], key[0], self.rank(key)

        rows = []
        for index, key in enumerate(sorted(locks, key=route_key), 1):
            b, r = key
            rows.append(dict(sequence=index, bin=b, sku=self.receipts[r]["sku"],
                             lot=self.receipts[r]["lot"], grn=r, quantity=locks[key]))
        return dict(walked_aisles=len(aisles), picks=rows)

    def pick(self, c):
        oid = c["id"]
        order = self.orders[oid]
        require(order["status"] == "RESERVED", f"Order {oid} is {order['status']}")
        order["status"] = "PICKED"
        faces = set()
        for (b, r), qty in order["locks"].items():
            self.move(r, qty, b, None, "PICK", oid)
            if self.bins[b]["type"] == "PICK_FACE":
                faces.add((b, self.receipts[r]["sku"]))
        for b, sku in sorted(faces):
            self.replenish(b, sku, oid)
        return dict(order=oid, status="PICKED", **self.route(order["locks"]))

    def replenish(self, face, sku, oid):
        capacity = self.bins[face]["capacity"]
        occupied = sum(q for _, q in self.contents(face))
        if occupied * 5 >= capacity:
            return
        need = min(capacity * 4 // 5 - occupied, self.space(face, sku))
        locks = self.locked()
        for key in sorted(self.stock, key=self.rank):
            b, r = key
            if self.bins[b]["type"] != "RESERVE" or self.receipts[r]["sku"] != sku or not self.eligible(key, 0):
                continue
            take = min(need, self.stock[key] - locks[key])
            if take:
                self.move(r, take, b, face, "REPLENISH", oid)
                need -= take
            if not need:
                break

    def count(self, c):
        b, sku = c["bin"], c["sku"]
        require(b in self.bins and sku in self.skus and b not in self.frozen, "Invalid count target")
        counted = integer(c["quantity"])
        recorded = sum(q for r, q in self.contents(b) if self.receipts[r]["sku"] == sku)
        frozen = should_freeze_bin(recorded, counted)
        if frozen:
            self.frozen[b] = sku
            self.release_invalid()
        self.counts[b, sku] = counted - recorded
        return dict(bin=b, recorded=recorded, counted=counted, frozen=frozen)

    def adjust(self, c):
        b, sku = c["bin"], c["sku"]
        delta = self.counts.pop((b, sku))
        require(self.frozen.get(b, sku) == sku, "Adjust the count that froze this bin first")
        self.frozen.pop(b, None)
        if delta < 0:
            for order in self.orders.values():
                if order["status"] == "RESERVED" and any(
                    k[0] == b and self.receipts[k[1]]["sku"] == sku for k in order["locks"]
                ):
                    order["status"] = "HELD"
            remaining = -delta
            for r, q in sorted(self.contents(b), key=lambda item: (self.receipts[item[0]]["received"], item[0])):
                if self.receipts[r]["sku"] != sku:
                    continue
                removed = min(q, remaining)
                if removed:
                    self.move(r, removed, b, None, "ADJUST", b)
                    remaining -= removed
                if q > removed and self.bins[b]["type"] != "QUARANTINE":
                    self.place(r, q - removed, True, b, b)
            require(not remaining, "Insufficient stock for adjustment")
        if delta > 0:
            r = c["grn"]
            require(self.receipts[r]["sku"] == sku, "Adjustment SKU mismatch")
            self.move(r, delta, None, b, "ADJUST", b)
        return dict(bin=b, adjustment=delta)

    def end_day(self, c):
        for (b, r), qty in sorted(self.stock.copy().items()):
            if qty and self.bins[b]["type"] != "QUARANTINE" and b not in self.frozen:
                if self.life(r) is not None and self.life(r) <= 7:
                    self.place(r, qty, True, b, "EOD")
        return {"status": "COMPLETE"}

    def report(self, c):
        totals = Counter()
        locks = self.locked()
        reserved = Counter()
        slow = Counter()
        for key, qty in self.stock.items():
            b, r = key
            sku = self.receipts[r]["sku"]
            if qty and sku == c.get("sku", sku):
                group = sku, self.receipts[r]["lot"], b
                totals[group] += qty
                reserved[group] += locks[key]
                if self.rank(key)[0]:
                    slow[group] += qty
        return [dict(sku=s, lot=l, bin=b, quantity=q, reserved=reserved[s, l, b],
                     slow_units=slow[s, l, b])
                for (s, l, b), q in sorted(totals.items())]

    def history(self, c):
        require(c["sku"] in self.skus, "Unknown SKU")
        return [event for event in self.audit if event["sku"] == c["sku"]]
