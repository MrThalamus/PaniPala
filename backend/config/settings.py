"""PaniPala Django settings. All configuration comes from environment variables
(see backend/.env.example and docs/MASTER_PROMPT.md section 3.3)."""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


def env_bool(key: str, default: bool = False) -> bool:
    return env(key, "1" if default else "0").strip().lower() in ("1", "true", "yes", "on")


def env_int(key: str, default: int) -> int:
    return int(env(key, str(default)))


def env_list(key: str, default: str = "") -> list[str]:
    return [x.strip() for x in env(key, default).split(",") if x.strip()]


# --- Core ---------------------------------------------------------------
DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = env("DJANGO_SECRET_KEY", "change-me")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
FRONTEND_URL = env("FRONTEND_URL", "http://localhost:5173")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "apps.core",
    "apps.accounts",
    "apps.pumps",
    "apps.bookings",
    "apps.billing",
    "apps.notifications",
    "apps.applink",
    "apps.subscriptions",
]

AUTH_USER_MODEL = "accounts.User"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "apps.core.middleware.LastSeenMiddleware",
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
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# --- Database -------------------------------------------------------------
_DATABASE_URL = env("DATABASE_URL", "sqlite:///db.sqlite3")
_POSTGRES = _DATABASE_URL.startswith(("postgres://", "postgresql://"))
DATABASES = {
    "default": dj_database_url.parse(
        _DATABASE_URL,
        # Production (Neon): keep connections 60 s and require TLS.
        conn_max_age=0 if DEBUG else 60,
        conn_health_checks=not DEBUG,
        ssl_require=_POSTGRES and not DEBUG,
    )
}
if _POSTGRES:
    # Neon's pooled endpoint is PgBouncer in transaction mode: no server-side cursors.
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
# Relative sqlite paths are resolved against backend/.
if DATABASES["default"]["ENGINE"].endswith("sqlite3"):
    name = str(DATABASES["default"]["NAME"])
    if not os.path.isabs(name):
        DATABASES["default"]["NAME"] = str(BASE_DIR / name)

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- I18n / time ------------------------------------------------------------
LANGUAGE_CODE = "en"
TIME_ZONE = "Asia/Dhaka"
USE_I18N = True
USE_TZ = True

# --- Static -------------------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Production: hashed + compressed files served by WhiteNoise (needs `collectstatic`).
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage" if DEBUG
                    else "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- CORS / CSRF ------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS", "http://localhost:5173")

# --- DRF / JWT ----------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "EXCEPTION_HANDLER": "apps.core.exceptions.exception_handler",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 30)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("JWT_REFRESH_DAYS", 7)),
    "ROTATE_REFRESH_TOKENS": True,
    "UPDATE_LAST_LOGIN": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# --- Applink ------------------------------------------------------------------
APPLINK_MODE = env("APPLINK_MODE", "mock")
APPLINK_BASE_URL = env("APPLINK_BASE_URL", "https://api.applink.com.bd")
APPLINK_APP_ID = env("APPLINK_APP_ID")
APPLINK_PASSWORD = env("APPLINK_PASSWORD")
APPLINK_OTP_APP_ID = env("APPLINK_OTP_APP_ID") or APPLINK_APP_ID
APPLINK_OTP_PASSWORD = env("APPLINK_OTP_PASSWORD") or APPLINK_PASSWORD
APPLINK_SMS_SOURCE_ADDRESS = env("APPLINK_SMS_SOURCE_ADDRESS")
APPLINK_TEL_PLUS = env_bool("APPLINK_TEL_PLUS", False)
APPLINK_WEBHOOK_SECRET = env("APPLINK_WEBHOOK_SECRET", "change-me")
APPLINK_ALLOWED_IPS = env_list("APPLINK_ALLOWED_IPS")
APPLINK_TIMEOUT_SECONDS = env_int("APPLINK_TIMEOUT_SECONDS", 10)
MOCK_SUBSCRIPTION_AUTO_CONFIRM = env_bool("MOCK_SUBSCRIPTION_AUTO_CONFIRM", True)

# --- SMS / plan / dev -----------------------------------------------------------
SMS_ENABLED = env_bool("SMS_ENABLED", True)
SMS_KEYWORD = env("SMS_KEYWORD", "PANI")
SMS_KEYWORD_REQUIRED = env_bool("SMS_KEYWORD_REQUIRED", True)
SMS_FORCE_ENGLISH = env_bool("SMS_FORCE_ENGLISH", False)
SUBSCRIPTION_REQUIRED = env_bool("SUBSCRIPTION_REQUIRED", True)
OWNER_PLAN_PRICE_TAKA = env_int("OWNER_PLAN_PRICE_TAKA", 50)
DEV_TOOLS_ENABLED = env_bool("DEV_TOOLS_ENABLED", False)
DEMO_ADMIN_PASSWORD = env("DEMO_ADMIN_PASSWORD", "change-me")

# --- Production hardening (DJANGO_DEBUG=0) ----------------------------------------
if not DEBUG:
    from django.core.exceptions import ImproperlyConfigured

    if SECRET_KEY in ("", "change-me"):
        raise ImproperlyConfigured("Set DJANGO_SECRET_KEY to a long random value when DJANGO_DEBUG=0.")
    # TLS ends at Nginx, which sets X-Forwarded-Proto.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SECURE_REDIRECT_EXEMPT = [r"^api/health/$"]  # plain-HTTP health checks from the server itself
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Short HSTS; no subdomains/preload (the API may live on a shared cloud domain).
    SECURE_HSTS_SECONDS = 3600
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
    X_FRAME_OPTIONS = "DENY"

# --- Logging: everything to stdout (journald / docker logs) -------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {"django": {"handlers": ["console"], "level": "INFO", "propagate": False}},
}
