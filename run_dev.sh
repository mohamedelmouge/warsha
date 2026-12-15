#!/usr/bin/env bash
# تشغيل محلي للتطوير (DEBUG + الدخول التجريبي).
set -e
if [ $# -eq 0 ]; then
  echo "الاستخدام: ./run_dev.sh runserver"
  echo "أو: ./run_dev.sh migrate / seed_demo / createsuperuser"
  exit 1
fi
export DJANGO_SETTINGS_MODULE=joinery.settings_dev
echo "[run_dev] إعدادات التطوير: joinery.settings_dev (DEBUG + الدخول التجريبي مفتوح)"
python manage.py "$@"
