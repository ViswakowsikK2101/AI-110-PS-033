# AI-110 Warehouse Putaway and Picking Engine

Team AI-110 · PS-033 · 6BTCSDS · Python 3.10+ · standard library

Replay layout, GRN and warehouse commands. Each output line is a JSON result. The bundled example and formats are team-authored pending the official Week 2 fixtures.

## Run from a fresh checkout

Run these commands from the repository root with Python 3.10 or newer.

```sh
python -m unittest discover -s tests -v
python -m warehouse --layout examples/layout.json --grns examples/grns.jsonl --commands examples/commands.jsonl
```

Expected closing inventory is 9 units of L1 and 65 of L2 in quarantine plus 35 of L2 in reserve. The audit explains the receipt, pick, refill, variance and quarantine transfers.

## Team contributions

| Owner | Module | Individual contribution |
|---|---|---|
| Viswakowsik K | Engine, CLI, integration and reports | Design, runtime, integration tests and demo |
| Vikasini Chandrakumar | Pallet placement | [Pallet split rule](warehouse/capacity.py) |
| Viswanath Madhusoodhanan | Count variance | [Freeze threshold](warehouse/cycle_count.py) |

## Inputs

See [example layout](examples/layout.json), [receipts](examples/grns.jsonl) and [commands](examples/commands.jsonl). Quantities are whole units, weights are kg, and dates use YYYY-MM-DD. Each command includes action and warehouse-local timestamp at. Files are each chronological and merged by timestamp. Optional --counts accepts another JSON Lines command file. Invalid input exits with status 1 and a diagnostic.

| Action | Fields beyond action and at |
|---|---|
| GRN | id, sku, lot, quantity, manufactured, expiry for tracked SKUs |
| ORDER | id, lines of sku and quantity, optional min_days (60) and allow_short (false) |
| CONFIRM | id of reserved order |
| COUNT | bin, sku, quantity counted |
| ADJUST | bin, sku, plus grn for a positive adjustment |
| EOD | none |
| STOCK | optional sku |
| AUDIT | sku |

## Design and demonstration

[Design PDF](docs/design.pdf) · [Design source](docs/design.md) · [Decision log](docs/decision-log.md) · [Five-minute captioned demo](docs/demo.mp4)
