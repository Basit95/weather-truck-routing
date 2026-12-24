# Weather-Aware Truck Routing

**Live app:** https://weather-truck-routing-ruddy.vercel.app/

Helps a truck driver choose the safest route based on weather, load weight and
travel time. Built with Django and React.

## What it does

- Finds up to three truck routes between two US cities.
- Checks the weather every 10, 25 or 50 miles, for the time the truck gets there.
- Applies the wind, rain, snow and load rules, and recommends the safest route.
- Shows routes, checkpoints and ETAs on a map.
- Shows a weather risk heatmap for the next 48 hours, with a time slider.

## Run it

You need Python 3.10+ and Node 20.19+.

Backend:

```
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py test
python manage.py runserver
```

On Mac or Linux, activate with `source .venv/bin/activate`.

Frontend, in a second terminal:

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## How it works

| File | Job |
|---|---|
| `backend/planner/risk.py` | Risk thresholds and load rules |
| `backend/planner/planner.py` | Checkpoints, ETAs, ranking and heatmap data |
| `backend/planner/services/` | Routing, weather and place search APIs |
| `frontend/src/components/` | Form, route cards, map and heatmap controls |
| `frontend/src/heatmap.ts` | Draws the heatmap image |

Routes are ranked by No Travel miles, Severe miles, High miles, average risk and
then travel time.

## Decisions

- **Shared edges.** 0.25 in/hr of rain is in both Moderate and High. The app uses
  the higher level.
- **No Travel comes first.** The brief ranks by Severe miles first. A road the
  truck may not use is worse, so No Travel miles are compared before that.
- **Segments use the worse end.** The road between two checkpoints gets the higher
  risk of the two.
- **Sustained wind.** The rules use wind speed. Gusts are shown but do not change
  the level.
- **Missing forecasts are errors.** They are never treated as good weather.

## Limits

- The routing API sometimes finds fewer than three routes. The app then asks for
  detours, and shows fewer than three if no sensible one exists.
- The public routing server refuses requests over 1,500 km. Longer trips are routed
  in parts through points along the way, so they load slower and can be somewhat
  longer than the best possible road.
- Travel times do not include driver rest breaks.
- On long trips the heatmap points are further apart, so it is less detailed.
- The free APIs have usage limits. The app asks the user to try again when it
  reaches one.

## APIs

- Routing: Valhalla, truck mode
- Weather and place search: Open-Meteo
- Map: OpenFreeMap with MapLibre