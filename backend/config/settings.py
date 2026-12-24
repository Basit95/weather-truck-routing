import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_BUILD = BASE_DIR.parent / "frontend" / "dist"

# On the server these come from environment variables. The defaults are for a laptop.
DEBUG = os.environ.get("DEBUG", "true") == "true"
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-key" if DEBUG else "")
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
if "RENDER_EXTERNAL_HOSTNAME" in os.environ:
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])

INSTALLED_APPS = ["planner"]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.gzip.GZipMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]
ROOT_URLCONF = "config.urls"

# Nothing is stored. Every plan is worked out from live data.
DATABASES = {}
USE_TZ = True
TIME_ZONE = "UTC"

# WhiteNoise serves the built React app from "/".
if FRONTEND_BUILD.exists():
    WHITENOISE_ROOT = FRONTEND_BUILD
WHITENOISE_INDEX_FILE = True
# Vite puts a hash in these file names, so browsers can keep them for good.
WHITENOISE_IMMUTABLE_FILE_TEST = r"^/assets/"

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