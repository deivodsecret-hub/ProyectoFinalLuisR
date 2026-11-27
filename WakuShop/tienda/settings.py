import os
from pathlib import Path
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev")
DEBUG = os.environ.get("DEBUG", "0") == "1"
ALLOWED_HOSTS = os.environ.get("ALLOWED_HOSTS", "*").split(",")
MODO_LOCAL = os.environ.get("MODO_LOCAL") == "1"  # modo emergencia: SQLite + Mongo/Redis simulados
INSTALLED_APPS = ["django.contrib.staticfiles", "ordenes", "catalogo", "carrito"]
MIDDLEWARE = [
    "whitenoise.middleware.WhiteNoiseMiddleware",  # sirve /static/ también con gunicorn
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
ROOT_URLCONF = "tienda.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
    "OPTIONS": {"context_processors": ["django.template.context_processors.request", "carrito.context.carrito"]},
}]
WSGI_APPLICATION = "tienda.wsgi.application"
DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "HOST": os.environ.get("PG_HOST"), "PORT": os.environ.get("PG_PORT", "5432"),
    "NAME": os.environ.get("PG_NAME"), "USER": os.environ.get("PG_USER"),
    "PASSWORD": os.environ.get("PG_PASSWORD"),
    "OPTIONS": {"connect_timeout": 3},
}}
if MODO_LOCAL:
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "local.sqlite3"}}
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
os.makedirs(STATIC_ROOT, exist_ok=True)
WHITENOISE_USE_FINDERS = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LANGUAGE_CODE = "es-mx"
USE_TZ = True
TIME_ZONE = "America/Mexico_City"
MONGO_URI = os.environ.get("MONGO_URI")
MONGO_DB = os.environ.get("MONGO_DB", "catalogo_db")
REDIS_URL = os.environ.get("REDIS_URL")
