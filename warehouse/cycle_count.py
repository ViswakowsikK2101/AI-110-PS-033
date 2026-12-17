def should_freeze_bin(recorded_units: int, counted_units: int) -> bool:
    """Apply the strict percentage and unit limits to a stock variance."""
    if min(recorded_units, counted_units) < 0:
        raise ValueError("Stock quantities must be nonnegative")
    variance = abs(counted_units - recorded_units)
    return variance * 100 > recorded_units * 2 or variance > 5
