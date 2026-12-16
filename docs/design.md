# AI-110 Warehouse Engine Design

Team AI-110 · PS-033 · 6BTCSDS · Python 3.10+

## Module ownership

Viswakowsik K owns the warehouse state, CLI, allocation and integration. Vikasini Chandrakumar owns pallet split decisions and their boundary tests. Viswanath Madhusoodhanan owns count thresholds and their boundary tests.

## State and command processing

A layout defines zones, warehouse-wide aisle numbers, bins and SKU master data. Each bin has a temperature, type, unit limit and kg limit. Each SKU specifies unit weight, home zone, temperature and expiry tracking. A GRN identifies one receipt batch. Physical stock uses the pair (bin, GRN), preserving arrival order even when a lot is received twice.

Replay events using their input timestamps. Before each event release expired or invalid reservations. Apply the command to a staged state and commit that state only after validation succeeds. Reservations lock stock without changing physical balances. Every physical movement records SKU, lot, receipt, time, source, destination, quantity, reason and reference.

## Business rule register

BR-01 Putaway. Quarantine receipts with at most 30 days remaining. Otherwise choose an existing same-SKU and lot bin, an empty home-zone bin, then another compatible empty bin. Use lowest ID within each tier. All placements enforce temperature and a maximum of two SKUs.

BR-02 Capacity. Limit units by free unit slots and free kg divided by SKU unit weight. The effective weight cap is the smaller of configured kg and 500 kg. A split must leave at least ten units. With 45 units and 40 free slots, try the next bin with all 45.

BR-03 Slow stock. For untracked inventory, flag receipts older than 90 calendar days and rank them after ordinary FIFO stock.

BR-04 Lot priority. Rank eligible tracked receipts by expiry, other receipts by arrival date; break date ties by bin ID. Physical route sorting happens after quantity allocation.

BR-05 Shelf life. Filter before ranking. A 59-day lot cannot satisfy a 60-day guarantee even when it is first in FEFO order. The default guarantee is 60 days.

BR-06 Reservations. Release an unconfirmed lock at its 48-hour deadline, including before another order at the same instant. Confirming an active reservation posts its physical picks.

BR-07 Replenishment. After picking, replenish below 20% toward 80% of unit capacity. Use eligible reserve stock in FEFO/FIFO order and subtract all active reservations. Exactly 20% does not trigger a move.

BR-08 Partial fulfilment. Plan the entire order first. Hold a short order without locking stock unless ALLOW_SHORT permits the available quantity. Report shortages per line.

BR-09 Expiry blocking. Block stock from midnight seven calendar days before expiry, including leap days. Move blocked stock to quarantine at end of day. Frozen bins await adjustment.

BR-10 Cycle counts. Freeze a bin if the absolute variance exceeds the smaller of 2% of recorded units and five units. Exactly two units on 100 passes. ADJUST removes shortages from the oldest receipt first and moves remaining affected stock to quarantine.

BR-11 Pick routes. Visit aisles ascending and alternate bin-number direction at each visited aisle. Print sequence, SKU, lot, receipt, bin and quantity, plus the number of visited aisles.

## Worked example

Receive 100 units each of TEA lots L1 and L2 into F and R. Reserve and confirm 85 from earlier-expiring L1. F has 15 units, which triggers a move of 65 from R to reach 80. Count 74 in F. The six-unit shortfall freezes F. ADJUST removes six from L1 and quarantines the remaining 74. Final physical stock is 109 units, including 35 in R.

## Verification

Run the boundary suite and replay the bundled example. Compare all available organizer pick lists and ending stock once official fixtures and formatting arrive. See the decision log for provisional interpretations.
