"""يقرأ بيانات الورشة الحقيقية (الاسم، الأسعار، الخامات) من ملف بره الريبو.

الملف الافتراضي: local/shop_data.json — ومجلد local/ مستثنى من git،
فأسعارك وعنوان ورشتك مش بتترفع على GitHub.
"""
import json
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from catalog.models import Hardware, Material, ShopSettings

SHOP_FIELDS = {
    "shop_name", "phone", "address", "currency",
    "vat_rate", "labor_rate_m2", "waste_percent",
}
MATERIAL_FIELDS = {
    "kind", "unit", "price", "thickness_mm", "profile_width_mm",
    "sheet_width_mm", "sheet_height_mm", "color", "is_active",
}
HARDWARE_FIELDS = {"role", "unit", "price", "is_active"}


def _decimal(value, where):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise CommandError(f"سعر مش رقم في {where}: {value!r}")


class Command(BaseCommand):
    help = "يحمّل بيانات الورشة الحقيقية من ملف JSON بره الريبو (local/shop_data.json افتراضيًا)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--path",
            default="local/shop_data.json",
            help="مسار ملف البيانات (نسبي لمجلد المشروع). خليه جوه local/ المستثنى من git.",
        )

    def handle(self, *args, **options):
        path = Path(options["path"]).expanduser()
        if not path.is_absolute():
            path = Path(settings.BASE_DIR) / path
        if not path.exists():
            raise CommandError(
                f"الملف مش موجود: {path}\n"
                "انسخ local/shop_data.example.json لـ local/shop_data.json واملأه ببياناتك."
            )

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise CommandError(f"الملف مش JSON سليم: {exc}")

        shop_data = data.get("shop") or {}
        unknown = set(shop_data) - SHOP_FIELDS
        if unknown:
            raise CommandError(f"حقول مش معروفة في shop: {', '.join(sorted(unknown))}")
        if shop_data:
            shop = ShopSettings.get()
            for field, value in shop_data.items():
                if field in ("vat_rate", "labor_rate_m2", "waste_percent"):
                    value = _decimal(value, f"shop.{field}")
                setattr(shop, field, value)
            shop.save()
            self.stdout.write(f"إعدادات الورشة: {shop.shop_name}")

        materials = 0
        for entry in data.get("materials", []):
            name = entry.get("name")
            kind = entry.get("kind")
            if not name or not kind:
                raise CommandError(f"خامة بدون name أو kind: {entry!r}")
            if kind not in dict(Material.KIND_CHOICES):
                raise CommandError(f"نوع خامة غير معروف: {kind}")
            unknown = set(entry) - MATERIAL_FIELDS - {"name", "kind"}
            if unknown:
                raise CommandError(f"حقول مش معروفة في خامة {name}: {', '.join(sorted(unknown))}")
            defaults = {k: v for k, v in entry.items() if k not in ("name", "kind")}
            if "price" in defaults:
                defaults["price"] = _decimal(defaults["price"], f"materials[{name}].price")
            Material.objects.update_or_create(name=name, kind=kind, defaults=defaults)
            materials += 1

        hardware = 0
        for entry in data.get("hardware", []):
            name = entry.get("name")
            if not name:
                raise CommandError(f"إكسسوار بدون name: {entry!r}")
            if "role" in entry and entry["role"] not in dict(Hardware.ROLE_CHOICES):
                raise CommandError(f"وظيفة إكسسوار غير معروفة: {entry['role']}")
            unknown = set(entry) - HARDWARE_FIELDS - {"name"}
            if unknown:
                raise CommandError(f"حقول مش معروفة في إكسسوار {name}: {', '.join(sorted(unknown))}")
            defaults = {k: v for k, v in entry.items() if k != "name"}
            if "price" in defaults:
                defaults["price"] = _decimal(defaults["price"], f"hardware[{name}].price")
            Hardware.objects.update_or_create(name=name, defaults=defaults)
            hardware += 1

        self.stdout.write(self.style.SUCCESS(
            f"تم: {materials} خامة و{hardware} إكسسوار من {path}. "
            "الملف ده لازم يفضل بره git (local/ مستثنى)."
        ))
