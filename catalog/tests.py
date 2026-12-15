import json
import tempfile
from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from catalog.models import Hardware, Material, ShopSettings


def write_json(data):
    directory = Path(tempfile.mkdtemp())
    path = directory / "shop_data.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


class LoadShopDataTests(TestCase):
    def test_loads_shop_materials_and_hardware(self):
        path = write_json({
            "shop": {"shop_name": "ورشة حقيقية", "phone": "0100", "vat_rate": "15", "labor_rate_m2": "200"},
            "materials": [
                {"name": "لوح أبيض", "kind": "panel", "unit": "m2", "price": "410.5", "thickness_mm": 18},
                {"name": "زجاج 6", "kind": "glass", "unit": "m2", "price": "300"},
            ],
            "hardware": [{"name": "مفصلة", "role": "hinge", "unit": "pcs", "price": "31"}],
        })
        out = StringIO()
        call_command("load_shop_data", path=str(path), stdout=out)

        shop = ShopSettings.get()
        self.assertEqual(shop.shop_name, "ورشة حقيقية")
        self.assertEqual(shop.vat_rate, Decimal("15.00"))
        self.assertEqual(Material.objects.get(name="لوح أبيض").price, Decimal("410.50"))
        self.assertEqual(Hardware.objects.get(name="مفصلة").price, Decimal("31.00"))
        self.assertIn("2 خامة", out.getvalue())

    def test_second_run_updates_instead_of_duplicating(self):
        path = write_json({
            "materials": [{"name": "لوح أبيض", "kind": "panel", "unit": "m2", "price": "500"}],
        })
        call_command("load_shop_data", path=str(path), stdout=StringIO())
        call_command("load_shop_data", path=str(path), stdout=StringIO())
        self.assertEqual(Material.objects.filter(name="لوح أبيض").count(), 1)

    def test_missing_file_is_a_clear_error(self):
        with self.assertRaises(CommandError):
            call_command("load_shop_data", path="/tmp/does-not-exist-shop-data.json", stdout=StringIO())

    def test_unknown_material_kind_is_rejected(self):
        path = write_json({"materials": [{"name": "حاجة", "kind": "wood", "price": "1"}]})
        with self.assertRaises(CommandError):
            call_command("load_shop_data", path=str(path), stdout=StringIO())
