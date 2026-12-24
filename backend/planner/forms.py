"""Django forms check the request before any real work starts."""

from datetime import timedelta, timezone as dt_timezone

from django import forms
from django.utils import timezone

MAX_DAYS_AHEAD = 7
MAX_HEATMAP_POINTS = 600


class DepartureAndLoadForm(forms.Form):
    departure = forms.DateTimeField()
    load_lb = forms.IntegerField(min_value=0, max_value=80_000)

    def clean_departure(self):
        departure = self.cleaned_data["departure"]
        now = timezone.now()
        # One hour of slack, so filling in the form slowly is not an error.
        if departure < now - timedelta(hours=1):
            raise forms.ValidationError("Departure is in the past.")
        if departure > now + timedelta(days=MAX_DAYS_AHEAD):
            raise forms.ValidationError(
                f"Departure must be within {MAX_DAYS_AHEAD} days. "
                "Forecasts further ahead are not reliable."
            )
        # The browser may send any time zone. The forecasts are in UTC, so use UTC.
        return departure.astimezone(dt_timezone.utc)


class TripForm(DepartureAndLoadForm):
    origin_lat = forms.FloatField(min_value=-90, max_value=90)
    origin_lng = forms.FloatField(min_value=-180, max_value=180)
    destination_lat = forms.FloatField(min_value=-90, max_value=90)
    destination_lng = forms.FloatField(min_value=-180, max_value=180)
    interval_miles = forms.TypedChoiceField(
        choices=[(10, "10"), (25, "25"), (50, "50")], coerce=int
    )

    def clean(self):
        data = super().clean()
        origin = (data.get("origin_lat"), data.get("origin_lng"))
        destination = (data.get("destination_lat"), data.get("destination_lng"))
        if None not in origin and origin == destination:
            raise forms.ValidationError("Origin and destination are the same place.")
        return data


class HeatmapForm(DepartureAndLoadForm):
    points = forms.JSONField()

    def clean_points(self):
        points = self.cleaned_data["points"]
        if not isinstance(points, list) or not 0 < len(points) <= MAX_HEATMAP_POINTS:
            raise forms.ValidationError("Send between 1 and 600 points.")
        try:
            points = [(float(lat), float(lng)) for lat, lng in points]
        except (TypeError, ValueError):
            raise forms.ValidationError("Each point must be [lat, lng].")
        if any(abs(lat) > 90 or abs(lng) > 180 for lat, lng in points):
            raise forms.ValidationError("A point is outside the map.")
        return points