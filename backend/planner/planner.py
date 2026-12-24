"""
The main flow: routes -> checkpoints -> weather at each ETA -> risk -> ranking.
"""

from collections import defaultdict
from datetime import timedelta

from . import risk
from .services.routing import get_routes
from .services.weather import cell_for, get_forecasts

HEATMAP_HOURS = 48
MILES_PER_DEGREE = 69
MAX_GAP = 5  # grid cells


def plan_trip(origin, destination, departure, load_lb, interval_miles):
    routes = get_routes(origin, destination, load_lb)

    stops_per_route = [
        place_checkpoints(route, departure, interval_miles) for route in routes
    ]
    all_stops = [stop for stops in stops_per_route for stop in stops]
    forecasts = get_forecasts(
        cells=[cell_for(stop["point"]) for stop in all_stops],
        start=departure,
        end=max(stop["eta"] for stop in all_stops),
    )
    for stop in all_stops:
        stop["weather"] = forecasts[cell_for(stop["point"])].at(stop["eta"])
        stop.update(risk.assess(stop["weather"], load_lb))

    options = []
    for number, (route, stops) in enumerate(zip(routes, stops_per_route), start=1):
        segments = build_segments(route, stops)
        options.append(
            {
                "id": number,
                "name": route.name,
                "summary": summarize(route, stops, segments),
                "checkpoints": [checkpoint_json(stop) for stop in stops],
                "segments": segments,
            }
        )

    options.sort(key=lambda option: ranking_key(option["summary"]))
    best = options[0]
    return {
        "departure": departure.isoformat(),
        "load_lb": load_lb,
        "recommended_id": best["id"],
        "safe_to_travel": best["summary"]["miles_by_level"][risk.NO_TRAVEL] == 0,
        "reason": explain_choice(options),
        "corridor": corridor_grid(routes),
        "routes": options,
    }


def place_checkpoints(route, departure, interval_miles):
    """Start, every `interval_miles` along the road, and the destination."""
    marks = []
    mile = 0
    while mile < route.total_miles - 1:  # avoids a checkpoint right before the end
        marks.append(mile)
        mile += interval_miles
    marks.append(route.total_miles)

    checkpoints = []
    for mile in marks:
        point, seconds = route.position_at(mile)
        eta = departure + timedelta(seconds=seconds)
        checkpoints.append({"mile": mile, "point": point, "eta": eta})
    return checkpoints


def build_segments(route, stops):
    """
    The road between each pair of checkpoints, with one risk level.

    A segment takes the worse level of its two ends. If the weather is bad at
    either end we treat the whole stretch as bad, because the safe side matters
    more than the exact mile where it starts.
    """
    segments = []
    index = 0
    for start, end in zip(stops, stops[1:]):
        path = [start["point"]]
        while index < len(route.points) and route.miles[index] < end["mile"]:
            if route.miles[index] > start["mile"]:
                path.append(route.points[index])
            index += 1
        path.append(end["point"])
        segments.append(
            {
                "level": max(start["level"], end["level"]),
                "miles": end["mile"] - start["mile"],
                # The map library wants [lng, lat]. 5 decimals is about 3 feet.
                "path": [[round(lng, 5), round(lat, 5)] for lat, lng in path],
            }
        )
    return segments


def summarize(route, stops, segments):
    miles_by_level = [0.0] * 5
    for segment in segments:
        miles_by_level[segment["level"]] += segment["miles"]

    # Each mile counts the same, so a short last segment does not skew the average.
    weighted = sum(level * miles for level, miles in enumerate(miles_by_level))
    return {
        "miles": round(route.total_miles, 1),
        "hours": round(route.total_seconds / 3600, 2),
        "arrival": stops[-1]["eta"].isoformat(),
        "miles_by_level": [round(miles, 1) for miles in miles_by_level],
        "average_risk": round(weighted / route.total_miles, 2),
        "worst_level": max(segment["level"] for segment in segments),
    }


def ranking_key(summary):
    """
    Python compares tuples from left to right, which is exactly the order the
    assessment asks for. The smallest tuple is the best route.

    No Travel comes first because a road that is closed to this truck is worse
    than any number of Severe miles.

    Miles are rounded to whole miles and average risk to one decimal. Without
    that, a 0.01 difference in risk would beat a route that is hours faster.
    """
    miles = summary["miles_by_level"]
    return (
        round(miles[risk.NO_TRAVEL]),
        round(miles[risk.SEVERE]),
        round(miles[risk.HIGH]),
        round(summary["average_risk"], 1),
        summary["hours"],
    )


def explain_choice(options):
    """One sentence on why the first option is the best one."""
    best = options[0]
    if best["summary"]["miles_by_level"][risk.NO_TRAVEL] > 0:
        return "Every route has No Travel weather. Delay the trip if you can."
    if len(options) == 1:
        return "This is the only practical route between these places."

    # Drivers will ask "why not the fastest one?", so compare with that route.
    rival = min(options, key=lambda option: option["summary"]["hours"])
    if rival is best:
        rival = options[1]

    reasons = [
        f"It avoids the No Travel weather on the route {rival['name']}.",
        f"It has fewer Severe miles than the route {rival['name']}.",
        f"It has fewer High miles than the route {rival['name']}.",
        f"It has a lower average risk than the route {rival['name']}.",
    ]
    ours, theirs = ranking_key(best["summary"]), ranking_key(rival["summary"])
    for our_value, their_value, reason in zip(ours, theirs, reasons):
        if our_value != their_value:
            return reason
    return "It is the fastest route, and no other route has a lower weather risk."


def checkpoint_json(stop):
    lat, lng = stop["point"]
    return {
        "mile": round(stop["mile"], 1),
        "lat": round(lat, 5),
        "lng": round(lng, 5),
        "eta": stop["eta"].isoformat(),
        "weather": stop["weather"],
        "level": stop["level"],
        "levels": stop["levels"],
    }

def corridor_grid(routes):
    """
    Grid points on and beside the routes, where the heatmap needs weather.

    Longer trips use a wider grid. That keeps the number of points small enough
    for the free weather API.
    """
    longest = max(route.total_miles for route in routes)
    step = round(min(max(longest / 1500, 0.15), 1.5), 2)
    walk = step * MILES_PER_DEGREE / 2

    cells = set()
    for route in routes:
        mile = 0
        while mile <= route.total_miles:
            (lat, lng), _ = route.position_at(mile)
            row, column = round(lat / step), round(lng / step)
            for row_offset in (-1, 0, 1):
                for column_offset in (-1, 0, 1):
                    cells.add((row + row_offset, column + column_offset))
            mile += walk

    # Fill small gaps between routes, so the heatmap has no holes.
    columns_by_row = defaultdict(list)
    for row, column in sorted(cells):
        columns_by_row[row].append(column)
    for row, columns in columns_by_row.items():
        for left, right in zip(columns, columns[1:]):
            if right - left <= MAX_GAP:
                cells.update((row, column) for column in range(left, right))

    points = [[round(r * step, 3), round(c * step, 3)] for r, c in sorted(cells)]
    return {"step": step, "points": points}


def build_heatmap(points, departure, load_lb):
    """Wind, rain and snow scores for every point, for each hour from 0 to 48."""
    hours = [departure + timedelta(hours=h) for h in range(HEATMAP_HOURS + 1)]
    forecasts = get_forecasts([cell_for(p) for p in points], hours[0], hours[-1])

    heatmap = {"wind": [], "rain": [], "snow": []}
    for point in points:
        forecast = forecasts[cell_for(point)]
        scores = [risk.heat_scores(forecast.at(hour), load_lb) for hour in hours]
        for condition in heatmap:
            heatmap[condition].append([score[condition] for score in scores])
    return heatmap