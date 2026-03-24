def pass_scanner_filter(data):
    """
    Required fields in data:
    - volume
    - avg_volume
    - day_change (percentage)
    - atr
    """

    # Volume condition
    if data.get("volume", 0) < data.get("avg_volume", 1) * 1.2:
        return False, "Volume below 1.2x average"

    # Daily momentum condition
    if abs(data.get("day_change", 0)) < 1:
        return False, "Day change less than 1%"

    # Volatility condition
    if data.get("atr", 0) <= 0:
        return False, "Low volatility"

    return True, "Scanner passed"
