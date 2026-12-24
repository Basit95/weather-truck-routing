"""The API endpoints. They check input, call the planner and return JSON."""

import json
from functools import wraps

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST

from .forms import HeatmapForm, TripForm
from .planner import build_heatmap, plan_trip
from .services.geocoding import search_places
from .services.http import ServiceError


def api_errors(view):
    """Turn a failed outside API into a clean 502 answer instead of a crash."""

    @wraps(view)
    def wrapper(request):
        try:
            return view(request)
        except ServiceError as error:
            return JsonResponse({"error": str(error)}, status=502)

    return wrapper


def validate(form_class, request):
    """Returns (clean data, None) or (None, error response)."""
    try:
        body = json.loads(request.body)
    except ValueError:
        body = None
    if not isinstance(body, dict):
        return None, JsonResponse({"error": "Send a JSON object."}, status=400)

    form = form_class(body)
    if form.is_valid():
        return form.cleaned_data, None

    field, messages = next(iter(form.errors.items()))
    label = "" if field == "__all__" else field.replace("_", " ").capitalize() + ": "
    return None, JsonResponse({"error": label + messages[0]}, status=400)


@require_GET
@api_errors
def places(request):
    query = request.GET.get("q", "").strip()
    if len(query) < 2:
        return JsonResponse({"places": []})
    return JsonResponse({"places": search_places(query[:80])})


@require_POST
@api_errors
def plan(request):
    data, error = validate(TripForm, request)
    if error:
        return error
    result = plan_trip(
        origin=(data["origin_lat"], data["origin_lng"]),
        destination=(data["destination_lat"], data["destination_lng"]),
        departure=data["departure"],
        load_lb=data["load_lb"],
        interval_miles=data["interval_miles"],
    )
    return JsonResponse(result)

@require_POST
@api_errors
def heatmap(request):
    data, error = validate(HeatmapForm, request)
    if error:
        return error
    return JsonResponse(
        build_heatmap(data["points"], data["departure"], data["load_lb"])
    )