"""إعدادات الإنتاج (الافتراضي). للتطوير المحلي استخدم joinery.settings_dev.

كل حاجة حساسة بتتقرأ من متغيرات البيئة، ومفيش أي قيمة سرية مكتوبة هنا.
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default=()):
    raw = os.environ.get(name, "")
    items = [part.strip() for part in raw.split(",") if part.strip()]
    return items or list(default)


# التطوير مش مفعّل افتراضيًا. لو عايزه: DJANGO_DEBUG=1 أو استخدم joinery.settings_dev.
DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY مش متظبط. ظبطه في البيئة قبل تشغيل السيرفر. "
        "للتطوير المحلي استخدم: python manage.py runserver --settings joinery.settings_dev"
    )

# لازم تحدد الدومينات المسموحة في الإنتاج، مثال: DJANGO_ALLOWED_HOSTS=warsha.example.com
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")

# الدخول التجريبي (بيانات demo) مقفول إلا لو اتفتح صريح.
ALLOW_DEMO_LOGIN = env_bool("ALLOW_DEMO_LOGIN", False)

# ولما يكون مقفول، /demo/ بيبقى صفحة شرح بس (مفيش تسجيل دخول ولا بيانات)،
# فبنسمح لها تفتح على HTTP عشان اللي بيشغّل runserver محليًا بإعدادات الإنتاج
# يشوف السبب بدل ما يتحوّل لـ HTTPS ويفشل الاتصال.
if not ALLOW_DEMO_LOGIN:
    SECURE_REDIRECT_EXEMPT = [r"^demo/?$"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "catalog",
    "designs",
    "billing",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "joinery.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "catalog.context.shop",
                "designs.context.nav",
            ],
        },
    },
]

WSGI_APPLICATION = "joinery.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        # انتظار قفل قاعدة البيانات بدل الفشل الفوري لما يكون فيه كتابة متزامنة.
        "OPTIONS": {"timeout": 20},
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
]

LANGUAGE_CODE = "en-us"  # الأرقام والفواصل لاتينية (12.50)، والنصوص عربي
TIME_ZONE = "Africa/Cairo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/login/"

CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# في الإنتاج: HTTPS وكوكيز آمنة افتراضيًا. لو بتشغّل على شبكة محلية بدون HTTPS
# اقفلهم صريح: DJANGO_SECURE_SSL_REDIRECT=0 DJANGO_SECURE_COOKIES=0
if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
    CSRF_COOKIE_SECURE = env_bool("DJANGO_SECURE_COOKIES", True)
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "0"))
