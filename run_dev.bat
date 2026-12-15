@echo off
REM تشغيل محلي للتطوير على ويندوز (DEBUG + الدخول التجريبي).
set DJANGO_SETTINGS_MODULE=joinery.settings_dev
python manage.py %*
