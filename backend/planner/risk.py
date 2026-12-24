LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)

# Where Moderate, High, Severe and No Travel begin.
WIND_LIMITS = [25, 35, 45, 55]  # mph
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

def heat_scores(weather, load_lb):
    """
    The same rules as a smooth 0-4 score, used only to colour the heatmap.

    The whole part of the score is the level: 2.5 means halfway through High.
    """
    wind = _score(weather["wind"], WIND_LIMITS)
    # A heavy load can push wind up a level. max() applies that without
    # repeating the load rules here.
    wind = max(wind, wind_level(weather["wind"], load_lb))
    return {
        "wind": round(wind, 2),
        "rain": round(_score(weather["rain"], RAIN_LIMITS), 2),
        "snow": round(_score(weather["snow"], SNOW_LIMITS), 2),
    }


def _score(value, limits):
    lower = 0
    for level, upper in enumerate(limits):
        if value < upper:
            return level + (value - lower) / (upper - lower)
        lower = upper
    return NO_TRAVEL