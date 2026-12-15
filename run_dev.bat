@echo off
REM تشغيل محلي للتطوير على ويندوز (DEBUG + الدخول التجريبي).
REM لازم تمرر أمر، مثال: run_dev.bat runserver
if "%~1"=="" (
  echo Usage: run_dev.bat runserver
  echo    or: run_dev.bat migrate / seed_demo / createsuperuser
  echo.
  echo Without a command nothing runs. Use: run_dev.bat runserver
  exit /b 1
)
set DJANGO_SETTINGS_MODULE=joinery.settings_dev
echo [run_dev] dev settings: joinery.settings_dev ^(DEBUG + demo login on^)
python manage.py %*
