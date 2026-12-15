#!/usr/bin/env bash
# تشغيل محلي للتطوير (DEBUG + الدخول التجريبي).
set -e
export DJANGO_SETTINGS_MODULE=joinery.settings_dev
python manage.py "$@"
