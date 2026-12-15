#!/usr/bin/env python3
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "joinery.settings")

    # تنبيه في التيرمنال لو حد شغّل runserver بإعدادات الإنتاج وهو بيجرب محليًا:
    # الدخول التجريبي مقفول فيها، فـ /demo/ هيفتح صفحة شرح مش دخول.
    if "runserver" in sys.argv[1:2] and "settings_dev" not in os.environ["DJANGO_SETTINGS_MODULE"]:
        print(
            "\n[warsha] Production settings are active: DEBUG off, demo login off, HTTPS redirect on.\n"
            "[warsha] For local development run: run_dev.bat runserver  (Windows)"
            "  /  ./run_dev.sh runserver  (Linux/macOS)\n"
        )

    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
