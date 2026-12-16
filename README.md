# AI-110 Warehouse Putaway and Picking Engine

Team AI-110 · PS-033 · 6BTCSDS · Python 3.10+ · standard library

Replay layout, GRN and warehouse commands. Each output line is a JSON result. The bundled example and formats are team-authored pending the official Week 2 fixtures.

## Run from a fresh checkout

Until the two owner PRs merge, apply any missing modules locally. These commands run in PowerShell at the repository root.

```powershell
if (!(Test-Path warehouse/capacity.py)) { git apply handoffs/vikasini.patch }
if (!(Test-Path warehouse/cycle_count.py)) { git apply handoffs/viswanath.patch }
python -m unittest discover -s tests -v
python -m warehouse --layout examples/layout.json --grns examples/grns.jsonl --commands examples/commands.jsonl
```

Expected closing inventory is 9 units of L1 and 65 of L2 in quarantine plus 35 of L2 in reserve. The audit explains the receipt, pick, refill, variance and quarantine transfers.

## Team contributions

| Owner | Module | Individual contribution |
|---|---|---|
| Viswakowsik K | Engine, CLI, integration and reports | Design, runtime, integration tests and demo |
| Vikasini Chandrakumar | Pallet placement | [Capacity handoff](handoffs/vikasini.patch) |
| Viswanath Madhusoodhanan | Count variance | [Cycle count handoff](handoffs/viswanath.patch) |

Start each owner branch from a clean checkout. Each member should use their own account, review the code, run the focused test and push their own commit. If using a fork, open the PR against this project's main branch. Merge both PRs with merge commits.

**Vikasini**

```sh
git switch -c vikasini/pallet-capacity
git apply handoffs/vikasini.patch
python -m unittest discover -s tests -p test_capacity.py -v
git add warehouse/capacity.py tests/test_capacity.py
git commit -m "Implement pallet placement and minimum remainder rule"
git push -u origin vikasini/pallet-capacity
```

**Viswanath**

```sh
git switch -c viswanath/cycle-count
git apply handoffs/viswanath.patch
python -m unittest discover -s tests -p test_cycle_count.py -v
git add warehouse/cycle_count.py tests/test_cycle_count.py
git commit -m "Implement cycle-count freeze threshold and boundary tests"
git push -u origin viswanath/cycle-count
```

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
