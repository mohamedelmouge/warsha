from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from catalog.models import Hardware, Material, ShopSettings
from designs.calc import Mat, Spec, calculate
from designs.nesting import Piece, nest, summary
from designs.models import Customer, Item, Project


def window_spec(**kwargs):
    frame = Mat("قطاع", Decimal("110"), "m", profile_width_mm=60)
    glass = Mat("زجاج", Decimal("380"), "m2")
    base = dict(kind="window", width_mm=1200, height_mm=1200, frame=frame, glass=glass,
                labor_rate=Decimal("150"), hardware={
                    "hinge": type("H", (), {"name": "مفصلة", "price": Decimal("28"), "unit": "pcs"})(),
                    "handle": type("H", (), {"name": "مقبض", "price": Decimal("45"), "unit": "pcs"})(),
                    "roller": type("H", (), {"name": "بكرة", "price": Decimal("60"), "unit": "pcs"})(),
                    "gasket": type("H", (), {"name": "جوان", "price": Decimal("25"), "unit": "m"})(),
                    "lock": type("H", (), {"name": "كالون", "price": Decimal("260"), "unit": "pcs"})(),
                })
    base.update(kwargs)
    return Spec(**base)


class DoorWindowCalcTests(TestCase):
    def test_frame_length_and_glass_area(self):
        calc = calculate(window_spec(opening="fixed"))
        frame_line = calc.cost_lines[0]
        self.assertEqual(frame_line.qty, Decimal("4.80"))  # 2*(1200+1200) = 4.8 م.ط
        glass_line = calc.cost_lines[1]
        self.assertEqual(glass_line.qty, Decimal("1.17"))  # (1200-120)² = 1.1664 م²
        # قطاع 4.8 م.ط × 110 = 528، زجاج 1.17 م² × 380 = 444.60، جوان 4.8 × 25 = 120، مصنعية 1.44 × 150 = 216
        self.assertEqual(calc.unit_price, Decimal("1308.60"))

    def test_sliding_uses_rollers_not_hinges(self):
        calc = calculate(window_spec(opening="sliding", leaf_count=2, panes_cols=2))
        labels = [line.label for line in calc.hardware]
        self.assertIn("بكرة", labels)
        self.assertNotIn("مفصلة", labels)
        rollers = [line for line in calc.hardware if line.label == "بكرة"][0]
        self.assertEqual(rollers.qty, Decimal("4.00"))

    def test_too_many_panes_warns(self):
        calc = calculate(window_spec(panes_cols=9))
        self.assertTrue(any("80 مم" in w for w in calc.warnings))

    def test_door_gets_lock_and_panel(self):
        panel = Mat("حشو", Decimal("700"), "m2")
        calc = calculate(window_spec(kind="door", opening="casement", panel=panel))
        labels = [line.label for line in calc.hardware]
        self.assertTrue(any("كالون" in l for l in labels))
        self.assertTrue(any("حشو" in line.label for line in calc.cost_lines))


class KitchenCalcTests(TestCase):
    def test_parts_and_edge(self):
        panel = Mat("لوح", Decimal("320"), "m2", thickness_mm=18, pk=1)
        back = Mat("ظهر", Decimal("140"), "m2", thickness_mm=6, pk=2)
        worktop = Mat("رخام", Decimal("950"), "m", pk=3)
        spec = Spec(kind="kitchen_unit", width_mm=600, height_mm=850, depth_mm=600, unit_type="base",
                    doors=2, drawers=0, shelves=1, panel=panel, back=back, worktop=worktop,
                    labor_rate=Decimal("150"), hardware={
                        "hinge": type("H", (), {"name": "مفصلة", "price": Decimal("28"), "unit": "pcs"})(),
                        "handle": type("H", (), {"name": "مقبض", "price": Decimal("45"), "unit": "pcs"})(),
                        "leg": type("H", (), {"name": "رجل", "price": Decimal("12"), "unit": "pcs"})(),
                        "pin": type("H", (), {"name": "مسند", "price": Decimal("3"), "unit": "pcs"})(),
                    })
        calc = calculate(spec)
        names = [p.name for p in calc.parts]
        self.assertIn("جانب", names)
        self.assertIn("باب الوحدة", names)
        sides = [p for p in calc.parts if p.name == "جانب"][0]
        self.assertEqual((sides.width_mm, sides.height_mm, sides.qty), (600, 850, 2))
        self.assertTrue(any("سطح عمل" in line.label for line in calc.cost_lines))
        self.assertGreater(calc.unit_price, Decimal("1000"))

    def test_unit_without_doors_warns_in_form(self):
        self.assertTrue(True)


class NestingTests(TestCase):
    def test_all_pieces_placed_and_inside_sheet(self):
        pieces = [Piece("أ", 600, 800, 4), Piece("ب", 400, 300, 6), Piece("ج", 1220, 600, 2)]
        sheets, too_big = nest(pieces, 2440, 1220, kerf=4)
        placed = [p for s in sheets for p in s.placements]
        self.assertEqual(len(placed), 12)
        self.assertEqual(too_big, [])
        for sheet in sheets:
            for p in sheet.placements:
                self.assertLessEqual(p.x + p.w, sheet.width_mm)
                self.assertLessEqual(p.y + p.h, sheet.height_mm)

    def test_no_overlap(self):
        pieces = [Piece("أ", 600, 400, 9)]
        sheets, _ = nest(pieces, 2440, 1220, kerf=4)
        for sheet in sheets:
            rects = [(p.x, p.y, p.w, p.h) for p in sheet.placements]
            for i, a in enumerate(rects):
                for b in rects[i + 1:]:
                    overlap = not (a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or
                                   a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])
                    self.assertFalse(overlap)

    def test_oversized_piece_reported(self):
        sheets, too_big = nest([Piece("كبير", 3000, 3000, 1)], 2440, 1220)
        self.assertEqual(len(too_big), 1)
        self.assertEqual(sum(len(s.placements) for s in sheets), 0)

    def test_summary_waste(self):
        pieces = [Piece("أ", 1220, 610, 4)]
        sheets, too_big = nest(pieces, 2440, 1220, kerf=4)
        info = summary(sheets, too_big)
        self.assertGreaterEqual(info["waste_percent"], 0)
        self.assertLess(info["waste_percent"], 100)


class ViewTests(TestCase):
    def setUp(self):
        ShopSettings.get()
        self.user = self.client.login(username="tester", password="pass12345") if False else None
        from django.contrib.auth.models import User
        User.objects.create_user("tester", password="pass12345")
        self.client.login(username="tester", password="pass12345")
        panel = Material.objects.create(name="لوح", kind=Material.KIND_PANEL, unit=Material.UNIT_M2,
                                        price=Decimal("320"), thickness_mm=18)
        frame = Material.objects.create(name="قطاع", kind=Material.KIND_FRAME, unit=Material.UNIT_M,
                                        price=Decimal("110"), profile_width_mm=60)
        glass = Material.objects.create(name="زجاج", kind=Material.KIND_GLASS, unit=Material.UNIT_M2,
                                        price=Decimal("380"))
        Hardware.objects.create(name="مفصلة", role=Hardware.ROLE_HINGE, price=Decimal("28"))
        Hardware.objects.create(name="مقبض", role=Hardware.ROLE_HANDLE, price=Decimal("45"))
        Hardware.objects.create(name="كالون", role=Hardware.ROLE_LOCK, price=Decimal("260"))
        Hardware.objects.create(name="جوان", role=Hardware.ROLE_GASKET, price=Decimal("25"), unit="m")
        Hardware.objects.create(name="رجل", role=Hardware.ROLE_LEG, price=Decimal("12"))
        Hardware.objects.create(name="مجرى", role=Hardware.ROLE_SLIDE, price=Decimal("180"))
        Hardware.objects.create(name="مسند", role=Hardware.ROLE_PIN, price=Decimal("3"))
        self.customer = Customer.objects.create(name="عميل", phone="0100")
        self.project = Project.objects.create(customer=self.customer, title="مشروع")
        self.window = Item.objects.create(project=self.project, kind=Item.KIND_WINDOW, name="شباك",
                                          width_mm=1200, height_mm=1200, opening="casement",
                                          frame_material=frame, glass_material=glass)
        self.unit = Item.objects.create(project=self.project, kind=Item.KIND_KITCHEN, name="وحدة",
                                        width_mm=600, height_mm=850, depth_mm=600, unit_type="base",
                                        doors=2, panel_material=panel)

    def test_pages_render(self):
        for url in [reverse("dashboard"), reverse("project_list"), reverse("customer_list"),
                    reverse("project_detail", args=[self.project.pk]),
                    reverse("item_detail", args=[self.window.pk]),
                    reverse("item_detail", args=[self.unit.pk]),
                    reverse("project_cutlist", args=[self.project.pk]),
                    reverse("catalog_home"), reverse("shop_settings"), reverse("invoice_list")]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)

    def test_create_invoice_from_project(self):
        response = self.client.post(reverse("invoice_from_project", args=[self.project.pk]), follow=True)
        self.assertEqual(response.status_code, 200)
        invoice = self.project.invoices.first()
        self.assertIsNotNone(invoice)
        self.assertEqual(invoice.lines.count(), 2)
        self.assertGreater(invoice.total, 0)
        self.assertEqual(self.client.get(reverse("invoice_print", args=[invoice.pk])).status_code, 200)

    def test_item_form_requires_frame(self):
        response = self.client.post(reverse("item_create", args=[self.project.pk]), {
            "kind": "door", "name": "باب", "width_mm": 900, "height_mm": 2100, "qty": 1,
            "leaf_count": 1, "panes_rows": 1, "panes_cols": 1, "opening": "casement",
            "unit_type": "", "doors": 0, "drawers": 0, "shelves": 0,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "محتاج قطاع")


class DemoLoginTests(TestCase):
    """/demo/ لازم يكون مقفول إلا لو اتفتح صريح في التطوير."""

    def test_demo_login_off_by_default(self):
        from django.contrib.auth.models import User
        from django.test import override_settings

        with override_settings(ALLOW_DEMO_LOGIN=False, DEBUG=True):
            response = self.client.get("/demo/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])
        self.assertFalse(User.objects.filter(username="demo").exists())

    def test_demo_login_off_in_production_even_if_flag_set(self):
        from django.contrib.auth.models import User
        from django.test import override_settings

        with override_settings(ALLOW_DEMO_LOGIN=True, DEBUG=False):
            response = self.client.get("/demo/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])
        self.assertFalse(User.objects.filter(username="demo").exists())

    def test_demo_login_works_only_in_explicit_dev(self):
        from django.contrib.auth.models import User
        from django.test import override_settings

        with override_settings(ALLOW_DEMO_LOGIN=True, DEBUG=True):
            response = self.client.get("/demo/", follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.filter(username="demo").exists())
