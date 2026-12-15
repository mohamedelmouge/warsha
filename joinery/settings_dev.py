"""إعدادات التطوير المحلي فقط — متستخدمهاش في النشر.

    python manage.py runserver --settings joinery.settings_dev
    (أو شغّل run_dev.sh / run_dev.bat)
"""
import os

# مفتاح تطوير ثابت، عشان تشغيل محلي من غير أي إعداد. ممنوع في الإنتاج.
os.environ.setdefault("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
os.environ.setdefault("DJANGO_DEBUG", "1")

from .settings import *  # noqa: E402,F401,F403

DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "0.0.0.0", "[::1]"]

# الدخول التجريبي شغال في التطوير بس.
ALLOW_DEMO_LOGIN = True

# محليًا على HTTP بدون شهادة.
SECURE_SSL_REDIRECT = False
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_HSTS_SECONDS = 0
