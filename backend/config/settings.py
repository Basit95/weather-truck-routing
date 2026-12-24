import os

# On the server these come from environment variables. The defaults are for a laptop.
DEBUG = os.environ.get("DEBUG", "true") == "true"
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-key" if DEBUG else "")
ALLOWED_HOSTS = ["localhost", "127.0.0.1", ".vercel.app"]

INSTALLED_APPS = ["planner"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# Nothing is stored. Every plan is worked out from live data.
DATABASES = {}
USE_TZ = True
TIME_ZONE = "UTC"

ROUTING_URL = "https://valhalla1.openstreetmap.de/route"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"

# Weather is kept in memory for a short time, so we do not call the API again.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "OPTIONS": {"MAX_ENTRIES": 5000},
    }
}