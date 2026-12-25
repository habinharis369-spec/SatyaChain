
"""
Django settings for SatyaChain config project.
"""

import os
from pathlib import Path

from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured


# =========================================================
# Base directory and environment configuration
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

# Load environment variables from config/.env
load_dotenv(BASE_DIR / "config" / ".env")


# =========================================================
# Security settings
# =========================================================

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")

if not SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY environment variable is not set."
    )

# Development mode locally; production mode on Railway.
DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() in (
    "true",
    "1",
    "yes",
)

# Read allowed hosts from environment variables
allowed_hosts_env = os.environ.get(
    "SATYACHAIN_ALLOWED_HOSTS",
    "localhost,127.0.0.1"
)

ALLOWED_HOSTS = [
    host.strip()
    for host in allowed_hosts_env.split(",")
    if host.strip()
]

# Base URL used when generating certificate QR codes
SATYACHAIN_BASE_URL = os.environ.get(
    "SATYACHAIN_BASE_URL",
    "http://127.0.0.1:8000"
).rstrip("/")


# =========================================================
# Application definition
# =========================================================

INSTALLED_APPS = [
    # Django built-in applications
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",

    # Third-party applications
    "rest_framework",

    # SatyaChain applications
    "accounts",
]


# =========================================================
# Middleware
# =========================================================

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]


# =========================================================
# URL configuration
# =========================================================

ROOT_URLCONF = "config.urls"


# =========================================================
# Template configuration
# =========================================================

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [
            BASE_DIR / "config" / "templates"
        ],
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


# =========================================================
# WSGI application
# =========================================================

WSGI_APPLICATION = "config.wsgi.application"


# =========================================================
# Database configuration - MySQL
# =========================================================

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.environ.get(
            "SATYACHAIN_DB_NAME",
            "satyachain_db"
        ),
        "USER": os.environ.get(
            "SATYACHAIN_DB_USER",
            "satya_app"
        ),
        "PASSWORD": os.environ.get("SATYACHAIN_DB_PASSWORD"),
        "HOST": os.environ.get(
            "SATYACHAIN_DB_HOST",
            "localhost"
        ),
        "PORT": os.environ.get(
            "SATYACHAIN_DB_PORT",
            "3306"
        ),
        "OPTIONS": {
            "charset": "utf8mb4",
        },
    }
}

# Check whether database password is configured
if not DATABASES["default"]["PASSWORD"]:
    raise ImproperlyConfigured(
        "SATYACHAIN_DB_PASSWORD environment variable is not set."
    )


# =========================================================
# Password validation
# =========================================================

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# =========================================================
# Internationalization
# =========================================================

LANGUAGE_CODE = "en-us"

TIME_ZONE = "Asia/Kolkata"

USE_I18N = True

USE_TZ = True


# =========================================================
# Static files configuration
# React production assets and Django static files
# =========================================================

STATIC_URL = "/static/"

# Directory where Vite generates the React production build
STATICFILES_DIRS = [
    BASE_DIR / "static",
]

# Destination used by python manage.py collectstatic
STATIC_ROOT = BASE_DIR / "staticfiles"


# =========================================================
# Media files
# Uploaded Certificate Images and Logos
# =========================================================

MEDIA_URL = "/media/"

MEDIA_ROOT = BASE_DIR / "media"


# =========================================================
# Email configuration
# =========================================================

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"


# =========================================================
# Default primary key field type
# =========================================================

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# =========================================================
# Django REST Framework configuration
# =========================================================

REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.AllowAny",
    ],
}
