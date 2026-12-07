import os
from pathlib import Path

from dotenv import load_dotenv
from kombu import Queue

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "change-me-in-production")
DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() == "true"
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if h.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "django_celery_beat",
    "scraper_app.apps.ScraperAppConfig",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

if os.environ.get("USE_SQLITE", "").lower() == "true":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.environ.get("POSTGRES_DB", "zomato_scraper"),
            "USER": os.environ.get("POSTGRES_USER", "postgres"),
            "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "jay"),
            "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
            "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:5173")
LOGIN_REDIRECT_URL = os.environ.get("LOGIN_REDIRECT_URL", FRONTEND_URL)

CORS_ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]
CORS_ALLOW_CREDENTIALS = True

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "CSRF_TRUSTED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if origin.strip()
]

SESSION_COOKIE_AGE = int(os.environ.get("SESSION_COOKIE_AGE", 1209600))
SESSION_COOKIE_SAMESITE = os.environ.get("SESSION_COOKIE_SAMESITE", "Lax")
SESSION_COOKIE_SECURE = os.environ.get("SESSION_COOKIE_SECURE", "False").lower() == "true"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "scraper_app.auth.drf_auth.ScraperSessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "scraper_app.auth.permissions.IsScraperAuthenticated",
    ],
    "DEFAULT_RENDERER_CLASSES": [
        "rest_framework.renderers.JSONRenderer",
    ],
}

GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.environ.get("GOOGLE_REDIRECT_URI", "http://127.0.0.1:8000/auth/google/callback/")

ZOMATO_COOKIE = os.environ.get("ZOMATO_COOKIE", "")
SLACK_WEBHOOK_URL = os.environ.get("SLACK_WEBHOOK_URL", "")

CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "pyamqp://guest:guest@localhost:5672//")
_result_backend = os.environ.get("CELERY_RESULT_BACKEND")
CELERY_RESULT_BACKEND = _result_backend if _result_backend else None
CELERY_SINGLE_QUEUE = os.environ.get("CELERY_SINGLE_QUEUE", "zomato_scraper_queue")
CELERY_SCHEDULER_QUEUE = os.environ.get("CELERY_SCHEDULER_QUEUE", "zomato_beat_queue")
CELERY_TASK_DEFAULT_QUEUE = CELERY_SINGLE_QUEUE
CELERY_QUEUE_MAX_PRIORITY = int(os.environ.get("CELERY_QUEUE_MAX_PRIORITY", 10))
CELERY_TASK_QUEUE_MAX_PRIORITY = CELERY_QUEUE_MAX_PRIORITY
CELERY_TASK_DEFAULT_PRIORITY = 5
CELERY_WORKER_PREFETCH_MULTIPLIER = int(os.environ.get("CELERY_WORKER_PREFETCH_MULTIPLIER", 1))
CELERY_TASK_QUEUES = (
    Queue(
        CELERY_SINGLE_QUEUE,
        queue_arguments={"x-max-priority": CELERY_QUEUE_MAX_PRIORITY},
    ),
    Queue(
        CELERY_SCHEDULER_QUEUE,
        queue_arguments={"x-max-priority": CELERY_QUEUE_MAX_PRIORITY},
    ),
)

SCRAPER_DISPATCH_BATCH_SIZE = int(os.environ.get("SCRAPER_DISPATCH_BATCH_SIZE", 30))
SCRAPER_DISPATCH_INTERVAL_SECONDS = int(os.environ.get("SCRAPER_DISPATCH_INTERVAL_SECONDS", 60))
SCRAPER_RETRY_INTERVAL_SECONDS = int(os.environ.get("SCRAPER_RETRY_INTERVAL_SECONDS", 180))
SCRAPER_MAX_TASK_RETRIES = int(os.environ.get("SCRAPER_MAX_TASK_RETRIES", 2))

REDIS_URL = os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")
METRICS_ENABLED = os.environ.get("METRICS_ENABLED", "True").lower() == "true"
METRICS_RETENTION_MS = int(os.environ.get("METRICS_RETENTION_MS", 604800000))

CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
