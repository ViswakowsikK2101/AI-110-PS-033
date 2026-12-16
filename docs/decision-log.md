# Decision log

Python 3.10+ and the standard library are the team's Week 1 choice. The engine replays timestamped commands in memory. The JSON layout and JSON Lines commands are provisional until organizer fixtures arrive.

Working assumptions for clarification on the assignment email thread:

- Within 30 days includes day 30. Quarantine takes precedence over ordinary placement. Apply the same capacity and temperature constraints there.
- Count records identify a SKU in a bin. Use recorded units for that SKU as the percentage baseline. An adjustment removes shortages in receipt order and quarantines remaining units of that SKU. Require a receipt reference for positive adjustments.
- Confirmation executes the pick. A frozen bin, quarantined stock or newly ineligible reservation releases the entire affected order and puts it on hold. Retrying a held order requires a new order ID.
- Aisle numbers are warehouse-wide. Count distinct visited aisles and start the first visited aisle in ascending bin-number order.
- Refill toward floor(80% of unit capacity), using only unlocked reserve units. If capacity or supply is insufficient, record the quantity actually moved.
- Preserve file order for events with equal timestamps, giving GRNs precedence over commands at the same time. Use warehouse-local ISO timestamps without offsets.
