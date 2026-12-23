LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)

# Where Moderate, High, Severe and No Travel begin.
RAIN_LIMITS = [0.10, 0.25, 0.50, 1.00]  # inches per hour
SNOW_LIMITS = [0.5, 1.0, 2.0, 3.0]  # inches per hour


def wind_level(mph, load_lb):
    if mph >= 55:
        return NO_TRAVEL
    if mph >= 45:
        return NO_TRAVEL if load_lb > 30_000 else SEVERE
    if mph >= 35:
        return SEVERE if load_lb > 40_000 else HIGH
    if mph >= 25:
        return MODERATE
    return LOW


def amount_level(amount, limits):
    # An amount exactly on a shared edge gets the higher level.
    moderate, high, severe, no_travel = limits
    if amount > no_travel:
        return NO_TRAVEL
    if amount >= severe:
        return SEVERE
    if amount >= high:
        return HIGH
    if amount >= moderate:
        return MODERATE
    return LOW


def assess(weather, load_lb):
    """The worst condition decides the overall level."""
    levels = {
        "wind": wind_level(weather["wind"], load_lb),
        "rain": amount_level(weather["rain"], RAIN_LIMITS),
        "snow": amount_level(weather["snow"], SNOW_LIMITS),
    }
    return {"level": max(levels.values()), "levels": levels}