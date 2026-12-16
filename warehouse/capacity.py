def units_to_place(pallet_units: int, free_units: int) -> int:
    """Return how many pallet units this candidate bin can receive."""
    if pallet_units <= 0 or free_units < 0:
        raise ValueError("Expected positive pallet units and nonnegative space")
    placed = min(pallet_units, free_units)
    if 0 < pallet_units - placed < 10:
        return 0
    return placed
