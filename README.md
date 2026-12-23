# Weather-Aware Truck Routing

Helps a truck driver choose the safest route based on weather, load weight and
travel time. Built with Django and React.

## Run the backend

```
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py test
python manage.py runserver
```

## APIs used

- Routing: Valhalla (truck mode)
- Weather and place search: Open-Meteo