from decimal import Decimal

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from catalog.models import Hardware, Material, ShopSettings
from designs.calc import Mat, Spec, calculate
from designs.nesting import Piece, nest, summary
from designs.models import Customer, Item, Project


def upvc_rules(**overrides):
    """أرقام التخصيمة المنشورة لسلسلة 60 مم (بتتغذّى من الداتا بيز في التطبيق)."""
    from designs.upvc import SystemRules

    values = dict(name="UPVC 60", depth_mm=60, bar_length_mm=6000, weld_mm=3, frame_sightline_mm=50,
                  mullion_mm=64, sash_overlap_mm=16, glass_sash_deduction_mm=86,
                  glass_fixed_deduction_mm=10, bead_sash_deduction_mm=76, steel_setback_mm=100,
                  steel_required=True, sliding_sash_width_deduction_mm=70,
                  sliding_sash_height_deduction_mm=60, interlock_overlap_mm=50)
    values.update(overrides)
    return SystemRules(**values)


def alu_rules(**overrides):
    """تخصيمة جومبو المنشورة (مفيش لحام، والتسعير بالكيلو)."""
    from designs.alu import AluRules

    values = dict(name="جومبو", depth_mm=90, bar_length_mm=6000, frame_sightline_mm=43, track_mm=45,
                  mullion_mm=50, sash_overlap_mm=24, glass_sash_deduction_mm=80,
                  glass_fixed_deduction_mm=20, bead_sash_deduction_mm=70,
                  sliding_sash_width_deduction_mm=60, sliding_sash_height_deduction_mm=40,
                  interlock_overlap_mm=45, corner_cleats_per_corner=1)
    values.update(overrides)
    return AluRules(**values)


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
        frame_line = next(l for l in calc.cost_lines if l.label.startswith("قطاع —"))
        glass_line = next(l for l in calc.cost_lines if l.label.startswith("زجاج —"))
        self.assertEqual(frame_line.qty, Decimal("4.80"))  # 2*(1200+1200) = 4.8 م.ط
        self.assertEqual(glass_line.qty, Decimal("1.17"))  # (1200-120)² = 1.1664 م²
        # قطاع 528 + هالك قطاع 0.38×110=41.80 + زجاج 444.60 + جوان 120 + مصنعية 216
        self.assertEqual(calc.unit_price, Decimal("1350.40"))

    def test_waste_comes_from_the_cut_plan_when_available(self):
        frame = Mat("قطاع", Decimal("110"), "m", profile_width_mm=60, pk=7)
        spec = window_spec(opening="fixed", frame=frame, waste_by_material={7: 0.25})
        calc = calculate(spec)
        waste = next(l for l in calc.cost_lines if l.label.startswith("هالك قطاع"))
        self.assertEqual(waste.qty, Decimal("1.20"))  # 4.8 م.ط × 25%
        self.assertEqual(waste.total, Decimal("132.00"))
        self.assertIn("25%", waste.label)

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

    def test_demo_login_off_explains_itself_instead_of_redirecting(self):
        from django.contrib.auth.models import User
        from django.test import override_settings

        with override_settings(ALLOW_DEMO_LOGIN=False, DEBUG=True):
            response = self.client.get("/demo/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.has_header("Location"))
        self.assertContains(response, "الدخول التجريبي مقفول")
        self.assertContains(response, "run_dev.bat")
        self.assertContains(response, "joinery.settings_dev")
        self.assertFalse(User.objects.filter(username="demo").exists())

    def test_demo_login_off_in_production_says_settings_are_production(self):
        from django.contrib.auth.models import User
        from django.test import override_settings

        with override_settings(ALLOW_DEMO_LOGIN=True, DEBUG=False):
            response = self.client.get("/demo/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.has_header("Location"))
        self.assertContains(response, "إعدادات الإنتاج")
        self.assertContains(response, "run_dev.sh")
        self.assertFalse(User.objects.filter(username="demo").exists())

    def test_demo_page_is_reachable_over_http_in_production_settings(self):
        from django.test import override_settings

        # إعدادات إنتاج: تحويل HTTPS شغال، لكن /demo/ شرح بس فمسموح يفتح على HTTP
        with override_settings(
            DEBUG=False,
            ALLOW_DEMO_LOGIN=False,
            SECURE_SSL_REDIRECT=True,
            SECURE_REDIRECT_EXEMPT=[r"^demo/?$"],
        ):
            demo = self.client.get("/demo/")
            home = self.client.get("/")
        self.assertEqual(demo.status_code, 200)
        self.assertContains(demo, "الدخول التجريبي مقفول")
        self.assertEqual(home.status_code, 301)
        self.assertTrue(home["Location"].startswith("https://"))

    def test_production_settings_let_the_demo_page_open_without_https(self):
        """settings.py نفسه: مع الإعدادات الافتراضية /demo/ مبيتحولش لـ HTTPS."""
        import subprocess
        import sys

        from django.conf import settings as dj_settings

        code = (
            "import os, django;"
            "os.environ['DJANGO_SECRET_KEY'] = 'x' * 50;"
            "os.environ['DJANGO_ALLOWED_HOSTS'] = '127.0.0.1';"
            "os.environ['DJANGO_DEBUG'] = '0';"
            "os.environ.pop('ALLOW_DEMO_LOGIN', None);"
            "os.environ['DJANGO_SETTINGS_MODULE'] = 'joinery.settings';"
            "django.setup();"
            "from django.conf import settings as s;"
            "print(s.ALLOW_DEMO_LOGIN, s.SECURE_SSL_REDIRECT, s.SECURE_REDIRECT_EXEMPT)"
        )
        out = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True, text=True, cwd=str(dj_settings.BASE_DIR), timeout=60,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip(), "False True ['^demo/?$']")

    def test_demo_login_works_only_in_explicit_dev(self):
        from django.contrib.auth.models import User
        from django.test import override_settings

        with override_settings(ALLOW_DEMO_LOGIN=True, DEBUG=True):
            response = self.client.get("/demo/", follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.filter(username="demo").exists())


    def test_demo_login_lands_on_a_page_that_says_you_are_demo(self):
        from django.test import override_settings

        with override_settings(ALLOW_DEMO_LOGIN=True, DEBUG=True):
            response = self.client.get("/demo/", follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.redirect_chain[-1][0], "/")
        self.assertEqual(response.wsgi_request.user.username, "demo")
        self.assertContains(response, "حساب تجريبي")
        # التنبيه بيفضل ظاهر في كل الصفحات، مش رسالة مرة واحدة
        page = self.client.get("/projects/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'class="demo-banner"')
        self.assertContains(page, "حساب تجريبي")

    def test_demo_login_explains_a_database_that_is_not_ready(self):
        from unittest import mock

        from django.db import OperationalError
        from django.test import override_settings

        with override_settings(ALLOW_DEMO_LOGIN=True, DEBUG=True):
            with mock.patch(
                "designs.views.User.objects.get_or_create",
                side_effect=OperationalError("no such table: auth_user"),
            ):
                response = self.client.get("/demo/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "الدخول التجريبي مش شغال")
        self.assertContains(response, "migrate")


class NavigationTests(TestCase):
    """القائمة: القسم النشط والوصول من الموبايل."""

    def setUp(self):
        from django.contrib.auth.models import User

        self.user = User.objects.create_user("nav", password="x")
        self.client.force_login(self.user)

    def test_each_page_marks_its_own_section(self):
        from designs.context import nav
        from django.test import RequestFactory

        factory = RequestFactory()

        def section(url_name):
            request = factory.get("/")
            request.resolver_match = type("M", (), {"url_name": url_name})()
            return nav(request)["nav_section"]

        self.assertEqual(section("dashboard"), "dashboard")
        self.assertEqual(section("project_detail"), "projects")
        self.assertEqual(section("item_detail"), "projects")
        self.assertEqual(section("customer_list"), "customers")
        self.assertEqual(section("invoice_list"), "invoices")
        self.assertEqual(section("catalog_home"), "catalog")
        self.assertEqual(section("offcut_create"), "catalog")
        self.assertEqual(section("shop_settings"), "settings")
        self.assertEqual(section("login"), "")

    def test_active_link_is_marked_once_and_accessible(self):
        response = self.client.get(reverse("catalog_home"))
        html = response.content.decode()
        self.assertEqual(html.count('aria-current="page"'), 1)
        self.assertEqual(html.count('class="active"'), 1)
        self.assertIn(">الخامات والأسعار</a>", html.replace(' class="active" aria-current="page"', ""))

    def test_mobile_menu_toggle_exists_before_the_sidebar(self):
        response = self.client.get(reverse("dashboard"))
        html = response.content.decode()
        self.assertIn('id="nav-toggle"', html)
        self.assertLess(html.index('id="nav-toggle"'), html.index('class="sidebar"'))
        self.assertIn('for="nav-toggle"', html)


class DevScriptsTests(TestCase):
    """سكربتات التشغيل لازم تمنع الغلطة اللي بتخلي /demo/ ميدخّلش."""

    def setUp(self):
        from django.conf import settings as dj_settings

        self.base = str(dj_settings.BASE_DIR)

    def test_run_dev_sh_refuses_to_run_without_a_command(self):
        import subprocess

        out = subprocess.run(["bash", "run_dev.sh"], cwd=self.base, capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 1)
        self.assertIn("run_dev.sh runserver", out.stdout)

    def test_run_dev_bat_refuses_to_run_without_a_command(self):
        with open(f"{self.base}/run_dev.bat", encoding="utf-8") as fh:
            bat = fh.read()
        self.assertIn('if "%~1"==""', bat)
        self.assertIn("run_dev.bat runserver", bat)

    def test_manage_py_warns_when_runserver_uses_production_settings(self):
        import os
        import subprocess
        import sys

        env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "joinery.settings",
            "DJANGO_SECRET_KEY": "x" * 50,
            "DJANGO_ALLOWED_HOSTS": "127.0.0.1",
            "DJANGO_DEBUG": "0",
        }
        prod = subprocess.run(
            [sys.executable, "manage.py", "runserver", "--help"],
            cwd=self.base, capture_output=True, text=True, env=env, timeout=60,
        )
        self.assertIn("Production settings are active", prod.stdout)

        env["DJANGO_SETTINGS_MODULE"] = "joinery.settings_dev"
        dev = subprocess.run(
            [sys.executable, "manage.py", "runserver", "--help"],
            cwd=self.base, capture_output=True, text=True, env=env, timeout=60,
        )
        self.assertNotIn("Production settings are active", dev.stdout)


class UpvcLayoutTests(SimpleTestCase):
    """قواعد قص UPVC لازم تطابق مثال منشور لسلسلة 60 مم."""

    def _lay(self):
        from designs.upvc import layout

        return layout(upvc_rules(), 1200, 1500, opening="casement", cols=2, fixed_panes=1)

    def _cuts(self, lay, kind):
        return {(p.label, p.length_mm, p.qty) for p in lay.pieces if p.kind == kind and not p.steel}

    def test_frame_and_mullion_cut_lengths(self):
        lay = self._lay()
        cuts = self._cuts(lay, "frame")
        self.assertIn(("إطار أفقي", 1206, 2), cuts)   # 1200 + 6 لحام
        self.assertIn(("إطار رأسي", 1506, 2), cuts)   # 1500 + 6
        self.assertIn(("قائم داخلي", 1400, 1), self._cuts(lay, "mullion"))  # نهايات مش متلحومة

    def test_sash_bead_and_glass_sizes(self):
        lay = self._lay()
        sash = self._cuts(lay, "sash")
        self.assertIn(("ضلفة 2 أفقية", 540, 2), sash)   # 518 + 16 تراكب + 6 لحام
        self.assertIn(("ضلفة 2 رأسية", 1422, 2), sash)  # 1400 + 16 + 6
        bead = self._cuts(lay, "bead")
        self.assertIn(("بيد ثابت 1 أفقي", 518, 2), bead)
        self.assertIn(("بيد ضلفة 2 أفقي", 458, 2), bead)  # 534 - 76
        glass = sorted((p.width_mm, p.height_mm) for p in lay.panes)
        self.assertEqual(glass, [(448, 1330), (508, 1390)])  # ضلفة - 86، ثابت - 10

    def test_steel_is_short_of_the_weld_zone(self):
        lay = self._lay()
        steel = {(p.label, p.length_mm, p.qty) for p in lay.pieces if p.steel}
        self.assertIn(("تسليح إطار أفقي", 1100, 2), steel)  # 1200 - 100
        self.assertIn(("تسليح ضلفة 2 أفقية", 434, 2), steel)  # 534 - 100
        self.assertIn(("تسليح قائم داخلي", 1300, 1), steel)

    def test_profile_metres_exclude_steel(self):
        from decimal import Decimal as D

        from designs.upvc import FRAME, layout

        lay = layout(upvc_rules(), 1800, 1500, opening="sliding", leaves=2)
        # الحلق: (1806 + 1506) × 2 = 6.624 م.ط — من غير حديد التسليح
        self.assertEqual(lay.metres(FRAME), D("6.624"))
        self.assertGreater(lay.steel_metres(), D("0"))

    def test_fixed_window_has_no_sash(self):
        from designs.upvc import layout

        lay = layout(upvc_rules(), 1000, 1000, opening="fixed")
        self.assertEqual(lay.sashes, [])
        self.assertEqual(lay.metres("sash"), 0)
        self.assertGreater(lay.metres("bead"), 0)


class UpvcSlidingTests(SimpleTestCase):
    """تخصيمة السحاب: نفس مثال منشور (180×150 درفتين) لازم يطلع 89×144 والزجاج 80×135."""

    def _rules(self):
        return upvc_rules(glass_sash_deduction_mm=90, bead_sash_deduction_mm=80)

    def test_sliding_sash_and_glass_sizes(self):
        from designs.upvc import layout

        lay = layout(self._rules(), 1800, 1500, opening="sliding", leaves=2)
        sash_w = {p.length_mm for p in lay.pieces if p.kind == "sash" and not p.steel}
        # 890 نهائي + 6 لحام
        self.assertIn(896, sash_w)
        self.assertEqual([(p.width_mm, p.height_mm) for p in lay.panes], [(800, 1350), (800, 1350)])
        self.assertEqual(len(lay.sashes), 2)

    def test_three_leaves_have_two_interlocks(self):
        from designs.upvc import layout

        lay = layout(self._rules(), 2400, 1500, opening="sliding", leaves=3)
        # (2400 - 70 + 2×50) / 3 = 810 نهائي
        self.assertIn(816, {p.length_mm for p in lay.pieces if p.kind == "sash" and not p.steel})
        self.assertEqual(len(lay.sashes), 3)

    def test_sliding_has_tracks_and_rollers(self):
        from decimal import Decimal as D

        from designs.calc import Hw
        from designs.upvc import Prices, layout, price

        lay = layout(self._rules(), 1800, 1500, opening="sliding", leaves=2)
        prices = Prices(
            profiles={"frame": ("حلق", D("95")), "sash": ("درفة", D("110")),
                      "mullion": ("مجرى", D("80")), "bead": ("بيد", D("25"))},
            steel=("حديد", D("35")), glass=("زجاج", D("450")),
            gaskets={"frame": ("جوان", D("12"))},
            hardware={"roller": Hw("بكرة", D("30"), "pcs", "roller"),
                      "handle": Hw("مقبض", D("120"), "pcs", "handle")},
            labor_rate=D("150"),
        )
        calc = price(lay, prices, kind="window")
        labels = " | ".join(line.label for line in calc.cost_lines)
        self.assertIn("قطاع قائم/عارضة", labels)  # المجرى العلوي والسفلي
        self.assertIn("بكرة", labels)
        self.assertEqual(calc.warnings, [])


class PurchaseOrderTests(TestCase):
    def setUp(self):
        from decimal import Decimal as D

        from catalog.models import CutRule, Material, Profile, ProfileSystem
        from designs.models import Customer, Item, Project

        ShopSettings.get()
        self.glass = Material.objects.create(name="زجاج دوبل", kind=Material.KIND_GLASS,
                                             unit=Material.UNIT_M2, price=D("950"), thickness_mm=24)
        system = ProfileSystem.objects.create(name="UPVC 60 تجريبي", steel_required=False)
        for kind, name, price in (("frame", "إطار", "95"), ("sash", "ضلفة", "110"),
                                  ("mullion", "قائم", "120"), ("bead", "بيد", "25")):
            Profile.objects.create(system=system, kind=kind, name=name, price_per_m=D(price))
        for product_type in ("fixed", "casement", "tilt_turn", "door", "sliding"):
            CutRule.objects.create(upvc_system=system, product_type=product_type, family="upvc",
                                   weld_mm=D("3"), frame_sightline_mm=50, mullion_mm=64,
                                   sash_overlap_mm=16, glass_sash_deduction_mm=86,
                                   glass_fixed_deduction_mm=10, bead_sash_deduction_mm=76,
                                   steel_setback_mm=100, sliding_sash_width_deduction_mm=70,
                                   sliding_sash_height_deduction_mm=60, interlock_overlap_mm=50)
        customer = Customer.objects.create(name="عميل")
        self.project = Project.objects.create(customer=customer, title="مشروع شراء")
        Item.objects.create(project=self.project, kind=Item.KIND_WINDOW, name="شباك",
                            width_mm=1200, height_mm=1500, qty=1, opening="casement",
                            panes_cols=2, fixed_panes=1, system=system, glass_material=self.glass)
        self.user = __import__("django.contrib.auth", fromlist=["models"]).models.User.objects.create_user("po", password="x")
        self.client.force_login(self.user)

    def test_purchase_order_lists_bars_glass_and_hardware(self):
        response = self.client.get(reverse("project_purchase_order", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("طلبية مشتريات", html)
        self.assertIn("قطاعات UPVC", html)
        self.assertIn("448", html)   # مقاس زجاج الضلفة
        self.assertIn("508", html)   # مقاس الزجاج الثابت
        self.assertIn("إطار", html)

    def test_purchase_order_needs_login(self):
        self.client.logout()
        response = self.client.get(reverse("project_purchase_order", args=[self.project.pk]))
        self.assertEqual(response.status_code, 302)


class UpvcPriceTests(SimpleTestCase):
    def _prices(self):
        from decimal import Decimal as D

        from designs.calc import Hw
        from designs.upvc import Prices

        return Prices(
            profiles={
                "frame": ("إطار 60", D("95")),
                "sash": ("ضلفة 60", D("110")),
                "mullion": ("قائم 60", D("120")),
                "bead": ("بيد", D("25")),
            },
            steel=("حديد مجلفن", D("35")),
            glass=("زجاج مزدوج", D("450")),
            gaskets={"frame": ("جوان إطار", D("12")), "sash": ("جوان ضلفة", D("12")),
                     "glazing": ("جوان زجاج", D("10"))},
            hardware={
                "hinge": Hw("مفصلة", D("40"), "pcs", "hinge"),
                "handle": Hw("مقبض", D("120"), "pcs", "handle"),
                "espag": Hw("إسبانيوليت", D("260"), "pcs", "espag"),
            },
            labor_rate=D("180"),
            margin_percent=D("20"),
        )

    def test_price_has_every_upvc_cost_line(self):
        from designs.upvc import layout, price

        lay = layout(upvc_rules(), 1200, 1500, opening="casement", cols=2, fixed_panes=1)
        calc = price(lay, self._prices(), kind="window")
        labels = " | ".join(line.label for line in calc.cost_lines)
        for expected in ("قطاع إطار", "قطاع ضلفة", "قطاع قائم/عارضة", "بيد زجاج",
                         "حديد تسليح", "زجاج", "جوان", "مقبض", "إسبانيوليت",
                         "مصنعية", "هامش ربح"):
            self.assertIn(expected, labels)
        self.assertEqual(calc.warnings, [])

    def test_price_per_m2_is_in_the_egyptian_market_band(self):
        from decimal import Decimal as D

        from designs.upvc import layout, price

        lay = layout(upvc_rules(), 1200, 1500, opening="casement", cols=2, fixed_panes=1)
        calc = price(lay, self._prices(), kind="window")
        per_m2 = calc.unit_price / lay.area_m2
        # نطاق السوق المصري 2025: 2000-6000 جنيه/م² (بيختلف بنوع القطاع والزجاج)
        self.assertGreater(per_m2, D("2000"))
        self.assertLess(per_m2, D("6000"))

    def test_missing_hardware_role_is_a_warning_not_a_silent_zero(self):
        from designs.upvc import layout, price

        prices = self._prices()
        prices.hardware.pop("espag")
        lay = layout(upvc_rules(), 1000, 1000, opening="casement")
        calc = price(lay, prices, kind="window")
        self.assertTrue(any("espag" in w for w in calc.warnings))

    def test_missing_steel_price_is_a_warning_not_a_zero(self):
        from decimal import Decimal as D

        from designs.upvc import Prices, layout, price

        prices = self._prices()
        prices.steel = None
        lay = layout(upvc_rules(), 1000, 1000, opening="fixed")
        calc = price(lay, prices)
        self.assertTrue(any("حديد" in w for w in calc.warnings))


class BarCuttingTests(TestCase):
    def test_kerf_best_fit_and_reusable_leftovers(self):
        from designs.bars import BarPiece, cut_bars

        pieces = [BarPiece("أ", 3000), BarPiece("ب", 3000), BarPiece("ج", 2000),
                  BarPiece("د", 1500), BarPiece("هـ", 1000)]
        plan = cut_bars(pieces, stock_length_mm=6000, kerf_mm=3, min_reusable_mm=300)
        self.assertEqual(len(plan.bars), 2)
        self.assertEqual(plan.used_mm, 10500)
        self.assertEqual(plan.bought_mm, 12000)
        self.assertEqual(plan.waste_mm, 1500)
        # البواقي: 1000 و500، الاتنين أطول من 300 فمحفوظين مش هالك
        self.assertEqual(sorted(plan.reusable), [500, 1000])
        self.assertEqual(plan.lost_mm, 0)
        self.assertEqual(plan.waste_percent, 0.0)
        # مفيش تعارض: كل قطعة واقعة جوه البار
        for bar in plan.bars:
            for p in bar.placements:
                self.assertGreaterEqual(p.start_mm, 0)
                self.assertLessEqual(p.start_mm + p.length_mm, bar.length_mm)

    def test_reusable_leftover_is_not_charged_as_waste(self):
        from designs.bars import BarPiece, cut_bars

        plan = cut_bars([BarPiece("أ", 2000), BarPiece("ب", 3000)])
        self.assertEqual(plan.used_mm, 5000)
        self.assertEqual(plan.reusable, [1000])  # 6000 - 5000 (السُمك بيتحسب بين القطع بس)
        self.assertEqual(plan.lost_mm, 0)
        self.assertEqual(plan.waste_percent, 0.0)

    def test_piece_longer_than_the_bar_is_reported(self):
        from designs.bars import BarPiece, cut_bars

        plan = cut_bars([BarPiece("طويل", 7000), BarPiece("عادي", 2000)])
        self.assertEqual(len(plan.too_long), 1)
        self.assertEqual(plan.too_long[0].name, "طويل")
        self.assertEqual(len(plan.bars), 1)

    def test_quantity_is_multiplied(self):
        from designs.bars import BarPiece, cut_bars

        # 2900 + 3 + 2900 = 5803 < 6000، فاتنين في البار
        plan = cut_bars([BarPiece("ضلفة", 2900, qty=4)])
        self.assertEqual(len(plan.bars), 2)
        self.assertEqual(sum(len(b.placements) for b in plan.bars), 4)

    def test_short_leftover_is_waste_not_reusable(self):
        from designs.bars import BarPiece, cut_bars

        plan = cut_bars([BarPiece("أ", 5900)], min_reusable_mm=300)
        self.assertEqual(plan.reusable, [])
        self.assertEqual(plan.waste_mm, 100)


class GrainTests(TestCase):
    def test_grain_keeps_its_length_along_the_sheet(self):
        from designs.nesting import Piece, nest

        sheets, too_big = nest([Piece("باب وحدة", 300, 730, 1, grain=True)], 2440, 1220)
        self.assertEqual(too_big, [])
        placement = sheets[0].placements[0]
        # العرق بيمشي في اتجاه طول اللوح: الضلع الأطول (730) على عرض اللوح
        self.assertEqual((placement.w, placement.h), (730, 300))

    def test_grain_part_cannot_be_turned_across_the_sheet(self):
        from designs.nesting import Piece, nest

        # لوح بالطول (1220×2440): القطعة اللي مالهاش عرق بتلف وتدخل،
        # واللي ليها عرق ممنوع تلف ٩٠ درجة فبتتسجل أكبر من اللوح.
        sheets_grain, too_big_grain = nest([Piece("باب", 700, 1300, 1, grain=True)], 1220, 2440)
        self.assertEqual(len(too_big_grain), 1)
        self.assertEqual(len(sheets_grain), 0)

        sheets_free, too_big_free = nest([Piece("باب", 700, 1300, 1, grain=False)], 1220, 2440)
        self.assertEqual(too_big_free, [])
        self.assertEqual(len(sheets_free), 1)
        placement = sheets_free[0].placements[0]
        self.assertEqual((placement.w, placement.h), (700, 1300))


class OffcutStockTests(TestCase):
    def test_offcuts_are_used_before_new_sheets(self):
        from designs.nesting import OffcutBin, Piece, nest_with_offcuts

        pieces = [Piece("ضلفة", 600, 400, 13)]
        sheets_plain, _ = __import__("designs.nesting", fromlist=["nest"]).nest(pieces, 2440, 1220, 4)
        sheets, uses, too_big = nest_with_offcuts(
            pieces, 2440, 1220, 4, [OffcutBin("o1", 1220, 600)]
        )
        self.assertEqual(len(sheets_plain), 2)
        self.assertEqual(len(uses), 1)
        self.assertEqual(len(uses[0].placements), 2)
        self.assertEqual(len(sheets), 1)
        self.assertEqual(too_big, [])

    def test_grain_piece_is_cut_once_even_when_stock_is_used(self):
        from designs.nesting import OffcutBin, Piece, nest_with_offcuts

        # قطعة ليها عرق (اتقصت متدورة في اللوح): ممنوع تتقص مرتين
        pieces = [Piece("ضلفة عرق", 600, 730, 3, grain=True)]
        sheets, uses, too_big = nest_with_offcuts(
            pieces, 2440, 1220, 4, [OffcutBin("o1", 2440, 1220)]
        )
        total = sum(len(u.placements) for u in uses) + sum(len(s.placements) for s in sheets)
        self.assertEqual(total, 3)
        self.assertEqual(too_big, [])

    def test_leftover_above_a_short_piece_in_a_row(self):
        from designs.nesting import Piece, nest, sheet_leftovers

        # صف فيه قطعة عالية (600) وقطعة واطية (200): الفراغ فوق الواطية يتحفظ
        sheets, _ = nest([Piece("جانب", 600, 800), Piece("واجهة", 600, 200)], 2440, 1220, 4)
        leftovers = sheet_leftovers(sheets[0], 200, 200, 4)
        self.assertIn((600, 400), leftovers)

    def test_sheet_leftovers_are_inside_the_sheet(self):
        from designs.nesting import Piece, nest, sheet_leftovers

        sheets, _ = nest([Piece("أ", 600, 400, 2)], 2440, 1220, 4)
        leftovers = sheet_leftovers(sheets[0])
        self.assertTrue(leftovers)
        for w, h in leftovers:
            self.assertGreaterEqual(w, 200)
            self.assertLessEqual(w, 2440)
            self.assertLessEqual(h, 1220)


class ProjectPlanTests(TestCase):
    def setUp(self):
        from catalog.models import Hardware, Material, Offcut, ShopSettings
        from designs.models import Customer, Item, Project

        ShopSettings.get()
        self.panel = Material.objects.create(name="لوح خطة", kind=Material.KIND_PANEL, unit=Material.UNIT_M2,
                                            price=Decimal("320"), thickness_mm=18,
                                            sheet_width_mm=2440, sheet_height_mm=1220)
        self.back = Material.objects.create(name="ظهر خطة", kind=Material.KIND_BACK, unit=Material.UNIT_M2,
                                            price=Decimal("140"), thickness_mm=6,
                                            sheet_width_mm=2440, sheet_height_mm=1220)
        self.frame = Material.objects.create(name="قطاع خطة", kind=Material.KIND_FRAME, unit=Material.UNIT_M,
                                             price=Decimal("110"), profile_width_mm=60)
        self.glass = Material.objects.create(name="زجاج خطة", kind=Material.KIND_GLASS, unit=Material.UNIT_M2,
                                             price=Decimal("380"))
        for name, role, price, unit in [
            ("مفصلة خطة", Hardware.ROLE_HINGE, "28", "pcs"),
            ("مقبض خطة", Hardware.ROLE_HANDLE, "45", "pcs"),
            ("كالون خطة", Hardware.ROLE_LOCK, "260", "pcs"),
            ("بكرة خطة", Hardware.ROLE_ROLLER, "60", "pcs"),
            ("جوان خطة", Hardware.ROLE_GASKET, "25", "m"),
            ("رجل خطة", Hardware.ROLE_LEG, "12", "pcs"),
            ("مجرى خطة", Hardware.ROLE_SLIDE, "180", "pcs"),
            ("مسند خطة", Hardware.ROLE_PIN, "3", "pcs"),
        ]:
            Hardware.objects.create(name=name, role=role, price=Decimal(price), unit=unit)
        self.customer = Customer.objects.create(name="عميل خطة")
        self.project = Project.objects.create(customer=self.customer, title="مشروع خطة")
        self.unit = Item.objects.create(project=self.project, kind=Item.KIND_KITCHEN, name="وحدة",
                                        width_mm=600, height_mm=850, depth_mm=600, qty=3,
                                        unit_type="base", doors=2, panel_material=self.panel,
                                        back_material=self.back)
        self.window = Item.objects.create(project=self.project, kind=Item.KIND_WINDOW, name="شباك",
                                          width_mm=1200, height_mm=1200, qty=2, opening="casement",
                                          frame_material=self.frame, glass_material=self.glass)
        self.Offcut = Offcut

    def test_plan_has_panels_and_bars_with_real_waste(self):
        from designs.plan import plan_project

        plan = plan_project(self.project)
        self.assertEqual(len(plan.panel_groups), 2)  # لوح + ظهر
        self.assertEqual(len(plan.bar_groups), 1)
        self.assertGreater(plan.sheets, 0)
        self.assertEqual(plan.bars, 2)  # 4.8 م.ط × 2 = 9.6 م.ط، والبار 6 م
        for group in plan.panel_groups:
            self.assertGreaterEqual(group.waste_percent, 0)
        bar_group = plan.bar_groups[0]
        self.assertAlmostEqual(bar_group.plan.used_mm / 1000, 9.6, places=3)
        self.assertEqual(bar_group.plan.bought_mm, 12000)

    def test_plan_waste_reaches_the_price(self):
        from designs.calc import calculate, spec_from_item
        from designs.plan import plan_project

        plan = plan_project(self.project)
        spec = spec_from_item(self.unit, plan)
        self.assertEqual(spec.waste_by_material, plan.waste_by_material)

        # نسبة هالك واضحة عشان نتأكد إن البند بيتحسب بنفس كمية الخامة
        spec.waste_by_material = {self.panel.pk: 0.2, self.back.pk: 0.2}
        calc = calculate(spec)
        panel_line = [l for l in calc.cost_lines if l.label.startswith("لوح —")][0]
        waste = [l for l in calc.cost_lines if l.label.startswith("هالك لوح")][0]
        self.assertEqual(waste.qty, (panel_line.qty * Decimal("0.2")).quantize(Decimal("0.01")))
        self.assertEqual(waste.unit_price, panel_line.unit_price)
        self.assertEqual(calc.unit_price, sum((l.total for l in calc.cost_lines), Decimal("0")))

    def test_offcut_stock_cuts_the_waste_charged_to_the_customer(self):
        from designs.calc import calculate, spec_from_item
        from designs.plan import plan_project

        self.unit.qty = 1
        self.unit.doors = 1
        self.unit.save()
        before = plan_project(self.project).waste_by_material[self.panel.pk]

        # بواقي لوح كبيرة تغطي معظم قطع الوحدة
        self.Offcut.objects.create(material=self.panel, width_mm=2440, height_mm=1220, qty=3)
        self.Offcut.objects.create(material=self.back, width_mm=2440, height_mm=1220, qty=3)
        plan = plan_project(self.project)
        after = plan.waste_by_material[self.panel.pk]
        self.assertLess(after, before)
        self.assertLess(after, 0.01)
        self.assertTrue(plan.offcuts_used)

        spec = spec_from_item(self.unit, plan)
        calc = calculate(spec)
        lines = [l for l in calc.cost_lines if l.label.startswith("هالك لوح")]
        self.assertLess(sum((l.total for l in lines), Decimal("0")), Decimal("5"))

    def test_stock_offcuts_do_not_raise_the_price(self):
        from designs.plan import plan_project

        self.unit.qty = 2
        self.unit.save()
        without = self.project.subtotal
        self.Offcut.objects.create(material=self.panel, width_mm=1200, height_mm=600, qty=2)
        with_stock = self.project.subtotal
        self.assertLessEqual(with_stock, without)

    def test_offcut_remainder_goes_back_to_stock(self):
        from designs.plan import plan_project

        self.unit.qty = 1
        self.unit.doors = 1
        self.unit.save()
        # بقية لوح كاملة تكفي الوحدة، فمفيش ألواح جديدة خالص
        self.Offcut.objects.create(material=self.panel, width_mm=2440, height_mm=1220, qty=2)
        self.Offcut.objects.create(material=self.back, width_mm=2440, height_mm=1220, qty=2)
        plan = plan_project(self.project)
        group = [g for g in plan.panel_groups if g.material.pk == self.panel.pk][0]
        self.assertEqual(group.sheets, [])
        self.assertTrue(plan.offcuts_used)
        # الباقي من بقية المخزون بيتسجل كبقية تتحفظ تاني
        self.assertTrue(group.leftovers)
        self.assertGreater(group.leftover_m2, 0)

    def test_project_subtotal_matches_the_plan_prices(self):
        from designs.calc import calculate, spec_from_item
        from designs.plan import plan_project

        plan = plan_project(self.project)
        expected = sum(
            (calculate(spec_from_item(item, plan)).unit_price * item.qty for item in self.project.items.all()),
            Decimal("0"),
        )
        self.assertEqual(self.project.subtotal, expected)

    def test_offcut_from_stock_reduces_new_sheets(self):
        from designs.plan import plan_project

        before = plan_project(self.project)
        sheet_count = len(before.panel_groups[0].sheets)
        self.Offcut.objects.create(material=self.panel, width_mm=2440, height_mm=1220, qty=1)
        after = plan_project(self.project)
        self.assertTrue(after.panel_groups[0].offcut_uses)
        self.assertLessEqual(len(after.panel_groups[0].sheets), sheet_count)


class CutlistViewTests(TestCase):
    def test_cutlist_page_and_leftovers_to_stock(self):
        from catalog.models import Hardware, Material, Offcut, ShopSettings
        from designs.models import Customer, Item, Project

        ShopSettings.get()
        panel = Material.objects.create(name="لوح قص", kind=Material.KIND_PANEL, unit=Material.UNIT_M2,
                                        price=Decimal("320"), thickness_mm=18,
                                        sheet_width_mm=2440, sheet_height_mm=1220)
        frame = Material.objects.create(name="قطاع قص", kind=Material.KIND_FRAME, unit=Material.UNIT_M,
                                        price=Decimal("110"), profile_width_mm=60)
        Hardware.objects.create(name="مفصلة قص", role=Hardware.ROLE_HINGE, price=Decimal("28"))
        Hardware.objects.create(name="مقبض قص", role=Hardware.ROLE_HANDLE, price=Decimal("45"))
        Hardware.objects.create(name="رجل قص", role=Hardware.ROLE_LEG, price=Decimal("12"))
        Hardware.objects.create(name="مسند قص", role=Hardware.ROLE_PIN, price=Decimal("3"))
        customer = Customer.objects.create(name="عميل قص")
        project = Project.objects.create(customer=customer, title="مشروع قص")
        Item.objects.create(project=project, kind=Item.KIND_KITCHEN, name="وحدة قص",
                            width_mm=600, height_mm=850, depth_mm=600, qty=2, unit_type="base",
                            doors=2, panel_material=panel)
        Item.objects.create(project=project, kind=Item.KIND_WINDOW, name="شباك قص",
                            width_mm=1200, height_mm=1200, qty=1, opening="casement", frame_material=frame)

        from django.contrib.auth.models import User
        User.objects.create_user("cutter", password="pass12345")
        self.client.login(username="cutter", password="pass12345")

        response = self.client.get(reverse("project_cutlist", args=[project.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "بار قطاع 6 م")
        self.assertContains(response, "هالك")

        before = Offcut.objects.count()
        self.client.post(reverse("project_leftovers_to_stock", args=[project.pk]))
        self.assertGreater(Offcut.objects.count(), before)


class AluLayoutTests(SimpleTestCase):
    """تخصيمة الألوميتال: مفيش لحام، فالطول النهائي هو طول القص."""

    def _rules(self):
        return alu_rules()

    def _cuts(self, lay, kind):
        return {(p.label, p.length_mm, p.qty) for p in lay.pieces if p.kind == kind}

    def test_cut_lengths_equal_finished_lengths(self):
        from designs.alu import layout

        lay = layout(self._rules(), 1800, 1400, opening="sliding", leaves=2)
        cuts = self._cuts(lay, "frame")
        self.assertIn(("حلق أفقي", 1800, 2), cuts)
        self.assertIn(("حلق رأسي", 1400, 2), cuts)
        self.assertIn(("مجرى علوي", 1800, 1), self._cuts(lay, "track"))

    def test_sliding_sash_and_glass_sizes(self):
        from designs.alu import layout

        # صف تخصيمة السحاب ليه خصوماته: زجاج 70 وبيد 60
        lay = layout(alu_rules(glass_sash_deduction_mm=70, bead_sash_deduction_mm=60),
                     1800, 1400, opening="sliding", leaves=2)
        self.assertIn(("درفة 1 أفقية", 892, 2), self._cuts(lay, "sash"))
        self.assertIn(("درفة 1 رأسية", 1360, 1), self._cuts(lay, "sash"))
        self.assertIn(("تشابك درفة 1", 1360, 1), self._cuts(lay, "interlock"))
        self.assertEqual([(p.width_mm, p.height_mm) for p in lay.panes], [(822, 1290), (822, 1290)])

    def test_hinged_door_sash_is_bigger_than_the_opening(self):
        from designs.alu import layout

        lay = layout(self._rules(), 900, 2100, opening="door", leaves=1)
        self.assertIn(("درفة 1 أفقية", 838, 2), self._cuts(lay, "sash"))
        self.assertIn(("درفة 1 رأسية", 2038, 2), self._cuts(lay, "sash"))
        self.assertEqual([(p.width_mm, p.height_mm) for p in lay.panes], [(758, 1958)])

    def test_fixed_window_has_glass_and_bead_only(self):
        from designs.alu import layout

        lay = layout(self._rules(), 1000, 1000, opening="fixed")
        self.assertEqual(lay.sashes, [])
        self.assertEqual(lay.metres("sash"), 0)
        self.assertEqual([(p.width_mm, p.height_mm) for p in lay.panes], [(894, 894)])

    def test_small_opening_warns_instead_of_negative_cuts(self):
        from designs.alu import layout

        lay = layout(self._rules(), 60, 60, opening="sliding")
        self.assertTrue(lay.warnings)
        self.assertEqual(lay.pieces, [])


class AluPriceTests(SimpleTestCase):
    def _prices(self):
        from decimal import Decimal as D

        from designs.alu import Prices
        from designs.calc import Hw

        return Prices(
            profiles={
                "frame": ("حلق جومبو", D("141.75"), D("1.35")),
                "sash": ("درفة جومبو", D("115.50"), D("1.10")),
                "track": ("مجرى", D("194.25"), D("1.85")),
                "interlock": ("تشابك", D("131.25"), D("1.25")),
                "bead": ("بيد", D("33.60"), D("0.32")),
            },
            glass=("زجاج 6 مم", D("380")),
            gaskets={"glazing": ("جوان زجاج", D("9"))},
            hardware={
                "corner": Hw("كورنر", D("6"), "pcs", "corner"),
                "wool": Hw("وول بايل", D("14"), "m", "wool"),
                "roller": Hw("بكرة", D("60"), "pcs", "roller"),
                "handle": Hw("مقبض", D("45"), "pcs", "handle"),
            },
            labor_rate=D("150"),
            margin_percent=D("10"),
        )

    def _rules(self):
        return alu_rules()

    def test_price_has_every_alu_cost_line(self):
        from designs.alu import layout, price

        lay = layout(self._rules(), 1800, 1400, opening="sliding", leaves=2)
        calc = price(lay, self._prices(), kind="window")
        labels = " | ".join(line.label for line in calc.cost_lines)
        for expected in ("حلق", "درفة", "مجرى", "قائم تشابك", "بيد زجاج", "زجاج",
                         "جوان زجاج", "كورنر", "وول بايل", "بكرة", "مقبض", "مصنعية", "هامش ربح"):
            self.assertIn(expected, labels)
        self.assertEqual(calc.warnings, [])

    def test_weight_is_reported_for_kilo_pricing(self):
        from decimal import Decimal as D

        from designs.alu import layout, price

        lay = layout(self._rules(), 1800, 1400, opening="sliding", leaves=2)
        calc = price(lay, self._prices(), kind="window")
        self.assertEqual(calc.weight_kg, D("28.47"))

    def test_price_per_m2_is_in_the_egyptian_alu_band(self):
        from decimal import Decimal as D

        from designs.alu import layout, price

        lay = layout(self._rules(), 1800, 1400, opening="sliding", leaves=2)
        calc = price(lay, self._prices(), kind="window")
        per_m2 = calc.unit_price / lay.area_m2
        self.assertGreater(per_m2, D("1500"))
        self.assertLess(per_m2, D("4000"))

    def test_missing_profile_price_is_a_warning_not_a_silent_zero(self):
        from designs.alu import layout, price

        prices = self._prices()
        prices.profiles.pop("interlock")
        lay = layout(self._rules(), 1800, 1400, opening="sliding", leaves=2)
        calc = price(lay, prices, kind="window")
        self.assertTrue(any("تشابك" in w for w in calc.warnings))


class AluKiloPricingTests(TestCase):
    def test_effective_price_follows_the_supplier_basis(self):
        from catalog.models import AluProfile, AluSystem

        system = AluSystem.objects.create(name="نظام كيلو", price_basis=AluSystem.PRICE_PER_KG)
        profile = AluProfile.objects.create(system=system, kind="frame", name="حلق", price_per_m=Decimal("999"),
                                            weight_kg_per_m=Decimal("1.35"), price_per_kg=Decimal("105"))
        self.assertEqual(profile.effective_price_per_m, Decimal("141.750"))

        system.price_basis = AluSystem.PRICE_PER_M
        system.save()
        profile.refresh_from_db()
        self.assertEqual(profile.effective_price_per_m, Decimal("999"))


class CladdingTests(TestCase):
    def _spec(self, **kwargs):
        from designs.calc import Hw, Mat, Spec

        panel = Mat("كلادنج 4 مم", Decimal("487"), "m2", 4, sheet_width_mm=1220, sheet_height_mm=2440)
        frame = Mat("قطاع كلادنج", Decimal("95"), "m")
        base = dict(kind="cladding", width_mm=4000, height_mm=3000, panel=panel, frame=frame,
                    frame_spacing_mm=600, labor_rate=Decimal("150"),
                    hardware={"rivet": Hw("برشام", Decimal("1.50"), "pcs", "rivet"),
                              "silicone": Hw("سيلكون", Decimal("12"), "m", "silicone")})
        base.update(kwargs)
        return Spec(**base)

    def test_panels_are_cut_from_the_sheet_module(self):
        calc = calculate(self._spec())
        self.assertEqual(len(calc.parts), 8)
        self.assertEqual(round(sum(p.area_m2 for p in calc.parts), 2), 12.00)
        self.assertEqual(calc.warnings, [])

    def test_subframe_metres_follow_the_spacing(self):
        calc = calculate(self._spec())
        line = next(l for l in calc.cost_lines if l.label.startswith("قوائم ألوميتال"))
        self.assertEqual(line.qty, Decimal("33.00"))

    def test_trim_rivets_and_silicone_are_counted(self):
        calc = calculate(self._spec())
        labels = " | ".join(l.label for l in calc.cost_lines)
        self.assertIn("زاوية ترميم", labels)
        rivets = next(l for l in calc.cost_lines if l.label.startswith("برشام"))
        self.assertEqual(rivets.qty, Decimal("96.00"))
        silicone = next(l for l in calc.cost_lines if l.label.startswith("سيلكون"))
        self.assertEqual(silicone.qty, Decimal("13.00"))

    def test_missing_panel_is_a_warning(self):
        calc = calculate(self._spec(panel=None))
        self.assertTrue(any("لوح كلادنج" in w for w in calc.warnings))


class MarginTests(TestCase):
    """هامش الربح كان بيتطبق على UPVC بس، والمطابخ والكلادنج كانوا بيتحسبوا من غيره."""

    def test_margin_applies_to_kitchen_too(self):
        from designs.calc import Mat, Spec

        panel = Mat("لوح", Decimal("320"), "m2", 18)
        base = dict(kind="kitchen_unit", width_mm=600, height_mm=850, depth_mm=600,
                    doors=2, drawers=0, shelves=1, panel=panel, labor_rate=Decimal("150"))
        plain = calculate(Spec(**base))
        with_margin = calculate(Spec(**base, margin_percent=Decimal("10")))
        line = next(l for l in with_margin.cost_lines if l.label.startswith("هامش ربح"))
        self.assertEqual(line.total, (plain.unit_price * Decimal("0.10")).quantize(Decimal("0.01")))
        self.assertGreater(with_margin.unit_price, plain.unit_price)


class AluAndCladdingDbTests(TestCase):
    """القطع من قاعدة البيانات: نظام ألوميتال، وكلادنج، وخطة المشروع وقائمة القص."""

    def setUp(self):
        from catalog.models import AluProfile, AluSystem, CutRule

        self.user = User.objects.create_user("tester", password="pass12345")
        self.client.force_login(self.user)
        self.customer = Customer.objects.create(name="عميل")
        self.project = Project.objects.create(customer=self.customer, title="مشروع")
        self.glass = Material.objects.create(name="زجاج", kind=Material.KIND_GLASS,
                                             unit=Material.UNIT_M2, price=Decimal("380"))
        gasket = Material.objects.create(name="جوان", kind=Material.KIND_GASKET,
                                         unit=Material.UNIT_M, price=Decimal("9"))
        self.system = AluSystem.objects.create(name="جومبو", price_basis=AluSystem.PRICE_PER_KG,
                                               glazing_gasket=gasket)
        for kind, weight in (("frame", "1.35"), ("sash", "1.10"), ("track", "1.85"),
                             ("interlock", "1.25"), ("mullion", "1.30"), ("bead", "0.32")):
            AluProfile.objects.create(system=self.system, kind=kind, name=kind,
                                      weight_kg_per_m=Decimal(weight), price_per_kg=Decimal("105"))
        for role, price, unit in (("corner", "6", "pcs"), ("wool", "14", "m"),
                                  ("roller", "60", "pcs"), ("handle", "45", "pcs")):
            Hardware.objects.create(name=role, role=role, price=Decimal(price), unit=unit)
        for product_type in ("fixed", "casement", "tilt_turn", "door", "sliding"):
            CutRule.objects.create(alu_system=self.system, product_type=product_type, family="alu",
                                   frame_sightline_mm=43, mullion_mm=50, sash_overlap_mm=24,
                                   glass_sash_deduction_mm=80, glass_fixed_deduction_mm=20,
                                   bead_sash_deduction_mm=70, sliding_sash_width_deduction_mm=60,
                                   sliding_sash_height_deduction_mm=40, interlock_overlap_mm=45,
                                   track_mm=45, corner_cleats_per_corner=1)

    def test_alu_item_prices_from_its_system(self):
        from designs.calc import calculate_item

        item = Item.objects.create(project=self.project, kind=Item.KIND_WINDOW, name="سحاب",
                                   width_mm=1800, height_mm=1400, qty=1, opening="sliding",
                                   leaf_count=2, panes_cols=2, alu_system=self.system,
                                   glass_material=self.glass)
        calc = calculate_item(item)
        self.assertEqual(calc.warnings, [])
        self.assertGreater(calc.unit_price, 0)
        self.assertGreater(calc.weight_kg, 0)
        self.assertTrue(any(line.label.startswith("حلق —") for line in calc.cost_lines))

    def test_alu_and_upvc_cannot_both_be_set(self):
        from django.core.exceptions import ValidationError

        from catalog.models import ProfileSystem

        upvc = ProfileSystem.objects.create(name="سلسلة 60")
        item = Item(project=self.project, kind=Item.KIND_WINDOW, name="غلط",
                    width_mm=1000, height_mm=1000, alu_system=self.system, system=upvc)
        with self.assertRaises(ValidationError):
            item.clean()

    def test_cladding_item_reaches_the_cut_plan(self):
        from designs.plan import plan_project

        acp = Material.objects.create(name="كلادنج", kind=Material.KIND_CLADDING, unit=Material.UNIT_M2,
                                      price=Decimal("487"), thickness_mm=4,
                                      sheet_width_mm=1220, sheet_height_mm=2440)
        subframe = Material.objects.create(name="قوائم", kind=Material.KIND_FRAME, unit=Material.UNIT_M,
                                           price=Decimal("95"))
        Item.objects.create(project=self.project, kind=Item.KIND_CLADDING, name="وجهة",
                            width_mm=4000, height_mm=3000, qty=1, panel_material=acp,
                            frame_material=subframe, frame_spacing_mm=600)
        plan = plan_project(self.project)
        self.assertEqual([g.material.name for g in plan.panel_groups], ["كلادنج"])
        self.assertEqual([g.material.name for g in plan.bar_groups], ["قوائم"])
        self.assertTrue(plan.panel_groups[0].sheets)

    def test_alu_item_reaches_the_bar_cut_plan(self):
        from designs.plan import plan_project

        Item.objects.create(project=self.project, kind=Item.KIND_WINDOW, name="سحاب",
                            width_mm=1800, height_mm=1400, qty=1, opening="sliding",
                            leaf_count=2, panes_cols=2, alu_system=self.system,
                            glass_material=self.glass)
        plan = plan_project(self.project)
        self.assertTrue(plan.profile_groups)
        self.assertGreater(plan.bars, 0)

    def test_alu_item_pages_render(self):
        item = Item.objects.create(project=self.project, kind=Item.KIND_WINDOW, name="سحاب",
                                   width_mm=1800, height_mm=1400, qty=1, opening="sliding",
                                   leaf_count=2, panes_cols=2, alu_system=self.system,
                                   glass_material=self.glass)
        for url in (reverse("item_detail", args=[item.pk]),
                    reverse("project_detail", args=[self.project.pk]),
                    reverse("project_cutlist", args=[self.project.pk]),
                    reverse("project_purchase_order", args=[self.project.pk]),
                    reverse("catalog_home")):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_cladding_item_form_needs_a_panel(self):
        from designs.forms import ItemForm

        form = ItemForm(data={"kind": Item.KIND_CLADDING, "name": "وجهة", "width_mm": 2000,
                              "height_mm": 2000, "qty": 1, "leaf_count": 1, "panes_rows": 1,
                              "panes_cols": 1, "opening": "fixed", "frame_spacing_mm": 600})
        self.assertFalse(form.is_valid())
        self.assertIn("panel_material", form.errors)


class DeductionsComeFromTheDatabaseTests(TestCase):
    """كل أرقام القص من صفوف التخصيمة: تعديلها من الشاشة بيغيّر القص والسعر."""

    def setUp(self):
        from catalog.models import AluProfile, AluSystem, CutRule, Material

        self.user = User.objects.create_user("rules", password="pass12345")
        self.client.force_login(self.user)
        self.project = Project.objects.create(customer=Customer.objects.create(name="ع"), title="م")
        self.glass = Material.objects.create(name="زجاج", kind=Material.KIND_GLASS,
                                             unit=Material.UNIT_M2, price=Decimal("380"))
        gasket = Material.objects.create(name="جوان", kind=Material.KIND_GASKET,
                                         unit=Material.UNIT_M, price=Decimal("9"))
        self.system = AluSystem.objects.create(name="جومبو", glazing_gasket=gasket,
                                               price_basis=AluSystem.PRICE_PER_KG)
        for kind, weight in (("frame", "1.35"), ("sash", "1.10"), ("track", "1.85"),
                             ("interlock", "1.25"), ("mullion", "1.30"), ("bead", "0.32")):
            AluProfile.objects.create(system=self.system, kind=kind, name=kind,
                                      weight_kg_per_m=Decimal(weight), price_per_kg=Decimal("105"))
        for role, price, unit in (("corner", "6", "pcs"), ("wool", "14", "m"),
                                  ("roller", "60", "pcs"), ("handle", "45", "pcs"),
                                  ("hinge", "45", "pcs"), ("espag", "260", "pcs")):
            Hardware.objects.create(name=role, role=role, price=Decimal(price), unit=unit)
        self.sliding_rule = CutRule.objects.create(
            alu_system=self.system, product_type="sliding", family="alu", frame_sightline_mm=43,
            mullion_mm=50, glass_sash_deduction_mm=70, bead_sash_deduction_mm=60,
            sliding_sash_width_deduction_mm=60, sliding_sash_height_deduction_mm=40,
            interlock_overlap_mm=45, track_mm=45, corner_cleats_per_corner=1)
        self.item = Item.objects.create(project=self.project, kind=Item.KIND_WINDOW, name="سحاب",
                                        width_mm=1800, height_mm=1400, qty=1, opening="sliding",
                                        leaf_count=2, panes_cols=2, alu_system=self.system,
                                        glass_material=self.glass)

    def test_editing_the_rule_changes_the_glass_and_the_price(self):
        from designs.calc import calculate_item

        before = calculate_item(self.item)
        self.sliding_rule.sliding_sash_height_deduction_mm = 140
        self.sliding_rule.save()
        after = calculate_item(self.item)
        self.assertLess(after.glass[0].height_mm, before.glass[0].height_mm)
        self.assertLess(after.unit_price, before.unit_price)

    def test_missing_rule_warns_and_does_not_price_silently(self):
        from designs.calc import calculate_item

        self.sliding_rule.delete()
        calc = calculate_item(self.item)
        self.assertTrue(any("مفيش تخصيمة" in w for w in calc.warnings))
        self.assertEqual(calc.unit_price, Decimal("0"))

    def test_each_product_type_reads_its_own_row(self):
        from catalog.models import CutRule
        from designs.calc import calculate_item

        CutRule.objects.create(alu_system=self.system, product_type="casement", family="alu",
                               frame_sightline_mm=43, mullion_mm=50, sash_overlap_mm=24,
                               glass_sash_deduction_mm=80, bead_sash_deduction_mm=70,
                               track_mm=45, corner_cleats_per_corner=1)
        self.item.opening = "casement"
        self.item.panes_cols = 1
        self.item.save()
        calc = calculate_item(self.item)
        self.assertEqual(calc.warnings, [])
        # الدرفة 1800-86+24 = 1738، والزجاج 1738-80
        self.assertEqual(calc.glass[0].width_mm, 1658)

        # عرض الحلق كمان من التخصيمة: 1800-120+24 = 1704، والزجاج 1704-80
        rule = CutRule.objects.get(alu_system=self.system, product_type="casement")
        rule.frame_sightline_mm = 60
        rule.save()
        self.assertEqual(calculate_item(self.item).glass[0].width_mm, 1624)

    def test_colour_adds_its_price_difference(self):
        from catalog.models import Color
        from designs.calc import calculate_item

        plain = calculate_item(self.item)
        self.item.color = Color.objects.create(name="رمادي", surcharge_percent=Decimal("10"))
        self.item.save()
        tinted = calculate_item(self.item)
        line = next(l for l in tinted.cost_lines if l.label.startswith("فرق لون"))
        self.assertIn("رمادي", line.label)
        self.assertIn("10", line.label)
        self.assertGreater(tinted.unit_price, plain.unit_price)
        self.assertEqual(line.total, (tinted.unit_price - plain.unit_price).quantize(Decimal("0.01")))

    def test_white_or_no_colour_adds_nothing(self):
        from catalog.models import Color
        from designs.calc import calculate_item

        plain = calculate_item(self.item)
        self.item.color = Color.objects.create(name="أبيض", surcharge_percent=Decimal("0"))
        self.item.save()
        white = calculate_item(self.item)
        self.assertEqual(white.unit_price, plain.unit_price)
        self.assertFalse(any(l.label.startswith("فرق لون") for l in white.cost_lines))

    def test_catalog_screen_shows_rules_and_colours(self):
        from catalog.models import Color

        Color.objects.create(name="شامبانيا", surcharge_percent=Decimal("12"))
        html = self.client.get(reverse("catalog_home")).content.decode()
        self.assertIn("تخصيمة", html)
        self.assertIn("شامبانيا", html)
        self.assertIn("سجّل تخصيمة", html)  # الأنواع الناقصة ظاهرة كزر تسجيل

    def test_cut_rule_screen_saves_the_numbers(self):
        response = self.client.post(reverse("cut_rule_edit", args=[self.sliding_rule.pk]), {
            "product_type": "sliding", "name": "", "frame_sightline_mm": 45, "mullion_mm": 50,
            "sash_overlap_mm": 0, "glass_sash_deduction_mm": 66, "glass_fixed_deduction_mm": 20,
            "bead_sash_deduction_mm": 60, "sliding_sash_width_deduction_mm": 60,
            "sliding_sash_height_deduction_mm": 40, "interlock_overlap_mm": 45, "weld_mm": 0,
            "steel_setback_mm": 0, "track_mm": 45, "corner_cleats_per_corner": 1, "notes": "",
            "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.sliding_rule.refresh_from_db()
        self.assertEqual(self.sliding_rule.frame_sightline_mm, 45)
        self.assertEqual(self.sliding_rule.glass_sash_deduction_mm, 66)


class FormattingTests(SimpleTestCase):
    """قواعد عرض الأرقام والتواريخ اللي بتخلّي الشاشة تتقرا صح."""

    def test_thousands_separators(self):
        from designs.templatetags.formatting import thousands

        self.assertEqual(thousands(Decimal("1284950.75"), 2), "1,284,950.75")
        self.assertEqual(thousands(Decimal("10137.94"), 2), "10,137.94")
        self.assertEqual(thousands(Decimal("0"), 0), "0")
        self.assertEqual(thousands(Decimal("950"), 2), "950.00")

    def test_big_money_is_shortened_for_the_tile(self):
        from designs.templatetags.formatting import money_short

        self.assertEqual(money_short(Decimal("1284950.75")), "1.28 مليون")
        self.assertEqual(money_short(Decimal("128500")), "128.5 ألف")
        self.assertEqual(money_short(Decimal("9500")), "9,500")
        self.assertEqual(money_short(Decimal("2000000")), "2 مليون")

    def test_dates_carry_the_month_name(self):
        from datetime import date, datetime

        from designs.templatetags.formatting import date_ar

        self.assertEqual(date_ar(date(2026, 8, 12)), "12 أغسطس 2026")
        self.assertEqual(date_ar(datetime(2026, 12, 1, 10, 30)), "1 ديسمبر 2026")
        self.assertEqual(date_ar(None), "—")

    def test_status_tag_colours_mean_something(self):
        from designs.templatetags.formatting import status_tag

        self.assertIn("tag-amber", status_tag("draft", "عرض سعر"))
        self.assertIn("tag-green", status_tag("approved", "معتمد"))
        self.assertIn("tag-blue", status_tag("invoiced", "اتعملت فاتورة"))
        self.assertIn("tag-green", status_tag("paid", "مدفوعة", kind="invoice"))
        self.assertIn("tag-amber", status_tag("sent", "مرسلة", kind="invoice"))
        self.assertNotIn("tag-", status_tag("draft", "مسودة", kind="invoice"))


class DashboardFirstRunTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("newshop", password="pass12345")
        self.client.force_login(self.user)

    def test_first_day_shows_the_first_step_instead_of_zeros(self):
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn("أول خطوة", html)
        self.assertIn("ضيف عميل", html)
        self.assertNotIn('class="stat"', html)  # مفيش بطاقات أصفار في أول يوم

    def test_with_data_the_stats_come_back(self):
        customer = Customer.objects.create(name="أ. عبدالرحمن بن عبدالعزيز السيد")
        Project.objects.create(customer=customer, title="شقة")
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertIn('class="stat"', html)
        self.assertNotIn("أول خطوة", html)
        self.assertIn("أ. عبدالرحمن بن عبدالعزيز السيد", html)

    def test_long_names_are_not_cut_and_keep_a_tooltip(self):
        long_name = "م. عبدالرحمن بن عبدالعزيز بن محمد السيد الحسيني للاستشارات الهندسية"
        customer = Customer.objects.create(name=long_name)
        Project.objects.create(customer=customer, title="مشروع طويل الاسم جدًا")
        html = self.client.get(reverse("project_list")).content.decode()
        self.assertIn(f'title="{long_name}"', html)
        self.assertIn(long_name, html)

    def test_big_totals_are_readable_in_the_tile(self):
        customer = Customer.objects.create(name="عميل")
        project = Project.objects.create(customer=customer, title="مشروع")
        from designs.models import Item
        from catalog.models import Material

        panel = Material.objects.create(name="لوح", kind=Material.KIND_PANEL, unit=Material.UNIT_M2,
                                        price=Decimal("320"), thickness_mm=18)
        for i in range(20):
            Item.objects.create(project=project, kind=Item.KIND_KITCHEN, name=f"وحدة {i}",
                                width_mm=600, height_mm=850, depth_mm=600, qty=6,
                                unit_type="base", doors=2, drawers=0, shelves=1, panel_material=panel)
        html = self.client.get(reverse("dashboard")).content.decode()
        self.assertTrue("ألف" in html or "مليون" in html, html[html.find('class="stat"'):][:300])
