"""بيانات تجريبية: خامات بأسعار السوق المصري التقريبية، عملاء، ومشروعين.

الأسعار دي نقطة بداية للتجربة، مش أسعار مؤكدة — عدّلها من صفحة «الخامات والأسعار».
"""
from decimal import Decimal

from django.core.management import BaseCommand, call_command
from django.utils import timezone

from billing.models import Invoice, InvoiceLine
from catalog.models import (AluProfile, AluSystem, Color, CutRule, Hardware, Material, ProductTemplate,
                            Profile, ProfileSystem, ShopSettings)
from designs.models import Customer, Item, Project


class Command(BaseCommand):
    help = "ينشئ بيانات تجريبية كاملة (خامات، إكسسوارات، قوالب، عملاء، مشاريع، فاتورة)."

    def handle(self, *args, **options):
        shop = ShopSettings.get()
        shop.shop_name = "ورشة UPVC والألوميتال"
        shop.phone = "0100 000 0000"
        shop.address = "المنصورة — شارع الجيش"
        shop.currency = "جنيه"
        shop.vat_rate = Decimal("14")
        shop.labor_rate_m2 = Decimal("150")
        shop.waste_percent = Decimal("8")
        shop.save()

        panel_white, _ = Material.objects.get_or_create(
            name="MDF ميلامين أبيض 18 مم",
            defaults=dict(kind=Material.KIND_PANEL, unit=Material.UNIT_M2, price=Decimal("320"),
                          thickness_mm=18, sheet_width_mm=2440, sheet_height_mm=1220, color="أبيض"),
        )
        panel_beech, _ = Material.objects.get_or_create(
            name="MDF ميلامين زان 18 مم",
            defaults=dict(kind=Material.KIND_PANEL, unit=Material.UNIT_M2, price=Decimal("365"),
                          thickness_mm=18, sheet_width_mm=2440, sheet_height_mm=1220, color="زان"),
        )
        door_panel, _ = Material.objects.get_or_create(
            name="حشو باب خشب موسكي",
            defaults=dict(kind=Material.KIND_PANEL, unit=Material.UNIT_M2, price=Decimal("700"),
                          thickness_mm=18, sheet_width_mm=2440, sheet_height_mm=1220),
        )
        back, _ = Material.objects.get_or_create(
            name="ظهر HDF 6 مم",
            defaults=dict(kind=Material.KIND_BACK, unit=Material.UNIT_M2, price=Decimal("140"),
                          thickness_mm=6, sheet_width_mm=2440, sheet_height_mm=1220),
        )
        glass_clear, _ = Material.objects.get_or_create(
            name="زجاج سيكوريت 6 مم شفاف",
            defaults=dict(kind=Material.KIND_GLASS, unit=Material.UNIT_M2, price=Decimal("380"), thickness_mm=6),
        )
        glass_double, _ = Material.objects.get_or_create(
            name="زجاج دوبل 24 مم",
            defaults=dict(kind=Material.KIND_GLASS, unit=Material.UNIT_M2, price=Decimal("950"), thickness_mm=24),
        )
        alu, _ = Material.objects.get_or_create(
            name="قطاع ألوميتال أبيض",
            defaults=dict(kind=Material.KIND_FRAME, unit=Material.UNIT_M, price=Decimal("110"), profile_width_mm=60),
        )
        upvc, _ = Material.objects.get_or_create(
            name="قطاع UPVC أبيض",
            defaults=dict(kind=Material.KIND_FRAME, unit=Material.UNIT_M, price=Decimal("145"), profile_width_mm=70),
        )
        worktop, _ = Material.objects.get_or_create(
            name="رخام جرانيت",
            defaults=dict(kind=Material.KIND_WORKTOP, unit=Material.UNIT_M, price=Decimal("950")),
        )

        hw_specs = [
            ("مفصلة هيدروليكية", Hardware.ROLE_HINGE, "28"),
            ("مقبض ألوميتال", Hardware.ROLE_HANDLE, "45"),
            ("كالون أمان", Hardware.ROLE_LOCK, "260"),
            ("بكرة سحاب", Hardware.ROLE_ROLLER, "60"),
            ("جوان/سيلكون", Hardware.ROLE_GASKET, "25"),
            ("رجل وحدة", Hardware.ROLE_LEG, "12"),
            ("مجرى درج تلسكوبي", Hardware.ROLE_SLIDE, "180"),
            ("مسند رف", Hardware.ROLE_PIN, "3"),
        ]
        for name, role, price in hw_specs:
            unit = Material.UNIT_M if role == Hardware.ROLE_GASKET else Material.UNIT_PCS
            Hardware.objects.get_or_create(name=name, defaults=dict(role=role, price=Decimal(price), unit=unit))

        ProductTemplate.objects.get_or_create(name="شباك ألوميتال سحاب ضلفتين", defaults=dict(
            kind=ProductTemplate.KIND_WINDOW, width_mm=1200, height_mm=1200, leaf_count=2,
            panes_rows=1, panes_cols=2, opening="sliding", frame_material=alu, glass_material=glass_clear))
        ProductTemplate.objects.get_or_create(name="شباك حمام ثابت", defaults=dict(
            kind=ProductTemplate.KIND_WINDOW, width_mm=600, height_mm=600, leaf_count=1,
            panes_rows=1, panes_cols=1, opening="fixed", frame_material=alu, glass_material=glass_clear))
        ProductTemplate.objects.get_or_create(name="باب شقة خشب", defaults=dict(
            kind=ProductTemplate.KIND_DOOR, width_mm=900, height_mm=2100, leaf_count=1,
            panes_rows=1, panes_cols=1, opening="casement", frame_material=alu,
            panel_material=door_panel, glass_material=None))
        ProductTemplate.objects.get_or_create(name="وحدة مطبخ أرضية 60", defaults=dict(
            kind=ProductTemplate.KIND_KITCHEN, width_mm=600, height_mm=850, depth_mm=600,
            unit_type="base", doors=2, drawers=0, shelves=1, panel_material=panel_white,
            worktop_material=worktop))
        ProductTemplate.objects.get_or_create(name="وحدة أدراج 60", defaults=dict(
            kind=ProductTemplate.KIND_KITCHEN, width_mm=600, height_mm=850, depth_mm=600,
            unit_type="base", doors=0, drawers=3, shelves=0, panel_material=panel_white,
            worktop_material=worktop))
        ProductTemplate.objects.get_or_create(name="وحدة حائط 60", defaults=dict(
            kind=ProductTemplate.KIND_KITCHEN, width_mm=600, height_mm=700, depth_mm=350,
            unit_type="wall", doors=2, drawers=0, shelves=1, panel_material=panel_white))

        # نظام UPVC: سلسلة 60 مم بقواعد القص (تتظبط من كتالوج المصنّع)
        steel, _ = Material.objects.get_or_create(
            name="حديد تسليح مجلفن",
            defaults=dict(kind=Material.KIND_STEEL, unit=Material.UNIT_M, price=Decimal("35")),
        )
        gasket_frame, _ = Material.objects.get_or_create(
            name="جوان إطار EPDM",
            defaults=dict(kind=Material.KIND_GASKET, unit=Material.UNIT_M, price=Decimal("12")),
        )
        gasket_sash, _ = Material.objects.get_or_create(
            name="جوان ضلفة EPDM",
            defaults=dict(kind=Material.KIND_GASKET, unit=Material.UNIT_M, price=Decimal("12")),
        )
        gasket_glazing, _ = Material.objects.get_or_create(
            name="جوان زجاج",
            defaults=dict(kind=Material.KIND_GASKET, unit=Material.UNIT_M, price=Decimal("10")),
        )
        system, _ = ProfileSystem.objects.get_or_create(
            name="UPVC سلسلة 60 أبيض",
            defaults=dict(depth_mm=60, chambers=3, bar_length_mm=6000, steel_required=True,
                          steel_material=steel, frame_gasket=gasket_frame, sash_gasket=gasket_sash,
                          glazing_gasket=gasket_glazing,
                          notes="أرقام التخصيمة في صفوف التخصيمة تحت — ظبّطها على كتالوج قطاعك."),
        )
        # تخصيمة السلسلة: صف لكل نوع منتج (الأرقام دي نقطة بداية، مش مقدسة)
        for product_type in ("fixed", "casement", "tilt_turn", "door", "sliding"):
            CutRule.objects.get_or_create(
                upvc_system=system, product_type=product_type,
                defaults=dict(family=CutRule.FAMILY_UPVC, weld_mm=Decimal("3"),
                              frame_sightline_mm=50, mullion_mm=64, sash_overlap_mm=16,
                              glass_sash_deduction_mm=86, glass_fixed_deduction_mm=10,
                              bead_sash_deduction_mm=76, steel_setback_mm=100,
                              sliding_sash_width_deduction_mm=70, sliding_sash_height_deduction_mm=60,
                              interlock_overlap_mm=50,
                              notes="من دليل تصنيع سلسلة 60 — عدّلها على كتالوج قطاعك."),
            )
        for kind, name, price in (
            ("frame", "إطار 60", "95"),
            ("sash", "ضلفة 60", "110"),
            ("mullion", "قائم/عارضة 60", "120"),
            ("bead", "بيد زجاج 60", "25"),
        ):
            Profile.objects.get_or_create(system=system, kind=kind, name=name,
                                          defaults=dict(price_per_m=Decimal(price)))

        # إكسسوارات UPVC (الأدوار اللي الحساب بيستخدمها)
        for name, role, price in (
            ("مفصلة UPVC", Hardware.ROLE_HINGE, "40"),
            ("مقبض UPVC بمفتاح", Hardware.ROLE_HANDLE, "120"),
            ("إسبانيوليت UPVC", Hardware.ROLE_ESPAG, "260"),
            ("طقم قلب وتفتيح", Hardware.ROLE_TILT_GEAR, "450"),
        ):
            Hardware.objects.get_or_create(name=name, defaults=dict(role=role, unit=Material.UNIT_PCS,
                                                                    price=Decimal(price)))


        # ===== الألوميتال: نظام جومبو سحاب، مورّده بيسعّر بالكيلو =====
        alu_gasket, _ = Material.objects.get_or_create(
            name="جوان زجاج ألوميتال EPDM",
            defaults=dict(kind=Material.KIND_GASKET, unit=Material.UNIT_M, price=Decimal("9")),
        )
        alu_system, _ = AluSystem.objects.get_or_create(
            name="جومبو سحاب — تخصيمة مبدئية",
            defaults=dict(depth_mm=90, bar_length_mm=6000, price_basis=AluSystem.PRICE_PER_KG,
                          glazing_gasket=alu_gasket,
                          notes="أرقام التخصيمة في صفوف التخصيمة — ظبّطها على كتالوج المصنّع."),
        )
        alu_rule_defaults = {
            "fixed": dict(glass_fixed_deduction_mm=20),
            "casement": dict(sash_overlap_mm=24, glass_sash_deduction_mm=80, bead_sash_deduction_mm=70),
            "tilt_turn": dict(sash_overlap_mm=24, glass_sash_deduction_mm=80, bead_sash_deduction_mm=70),
            "door": dict(sash_overlap_mm=24, glass_sash_deduction_mm=80, bead_sash_deduction_mm=70),
            "sliding": dict(glass_sash_deduction_mm=70, bead_sash_deduction_mm=60,
                            sliding_sash_width_deduction_mm=60, sliding_sash_height_deduction_mm=40,
                            interlock_overlap_mm=45),
        }
        for product_type, extra in alu_rule_defaults.items():
            CutRule.objects.get_or_create(
                alu_system=alu_system, product_type=product_type,
                defaults=dict(family=CutRule.FAMILY_ALU, frame_sightline_mm=43, mullion_mm=50,
                              track_mm=45, corner_cleats_per_corner=1,
                              notes="من تخصيمة جومبو — عدّلها على كتالوج المصنّع.", **extra),
            )
        for kind, name, weight in (
            ("frame", "حلق جومبو", "1.35"),
            ("sash", "درفة جومبو", "1.10"),
            ("track", "مجرى علوي/سفلي", "1.85"),
            ("interlock", "قائم تشابك", "1.25"),
            ("mullion", "قائم/عارضة جومبو", "1.30"),
            ("bead", "بيد زجاج ألوميتال", "0.32"),
        ):
            AluProfile.objects.get_or_create(
                system=alu_system, kind=kind, name=name,
                defaults=dict(price_per_kg=Decimal("105"), weight_kg_per_m=Decimal(weight)),
            )

        # إكسسوارات الألوميتال والكلادنج
        for name, role, price, unit in (
            ("كورنر تجميع ألوميتال", Hardware.ROLE_CORNER, "6", Material.UNIT_PCS),
            ("سلك وول بايل", Hardware.ROLE_WOOL, "14", Material.UNIT_M),
            ("برشام كلادنج", Hardware.ROLE_RIVET, "1.50", Material.UNIT_PCS),
            ("سيلكون كلادنج", Hardware.ROLE_SILICONE, "12", Material.UNIT_M),
        ):
            Hardware.objects.get_or_create(name=name, defaults=dict(role=role, unit=unit, price=Decimal(price)))

        # ===== الكلادنج: لوح ACP 1220×2440 وقوائم ألوميتال =====
        acp, _ = Material.objects.get_or_create(
            name="كلادنج ألومنيوم كومبوزيت 4 مم أبيض",
            defaults=dict(kind=Material.KIND_CLADDING, unit=Material.UNIT_M2, price=Decimal("487"),
                          thickness_mm=4, sheet_width_mm=1220, sheet_height_mm=2440, color="أبيض"),
        )
        cladding_frame, _ = Material.objects.get_or_create(
            name="قطاع كلادنج (قائم/زاوية) أبيض",
            defaults=dict(kind=Material.KIND_FRAME, unit=Material.UNIT_M, price=Decimal("95"), profile_width_mm=40),
        )

        # ===== الألوان: أبيض أساس، والباقي بفرق سعر =====
        colours = {}
        for name, code, hex_code, surcharge in (
            ("أبيض", "RAL 9016", "#f2f2f0", "0"),
            ("لامينيت خشبي", "WR-08", "#a97b4f", "15"),
            ("رمادي أنثراسيت", "RAL 7016", "#383e42", "10"),
            ("شامبانيا", "RAL 1035", "#8b8574", "12"),
            ("أزرق", "RAL 5010", "#0e294b", "10"),
        ):
            colours[name], _ = Color.objects.get_or_create(
                name=name, defaults=dict(code=code, hex_code=hex_code, surcharge_percent=Decimal(surcharge)),
            )
        white = colours["أبيض"]

        customer, _ = Customer.objects.get_or_create(
            name="أ. محمود عبد الرحمن",
            defaults=dict(phone="0100 111 2222", address="التجمع الخامس — الحي الأول", notes="بيتابع على الواتساب."),
        )
        customer2, _ = Customer.objects.get_or_create(
            name="م. سارة فتحي",
            defaults=dict(phone="0111 333 4444", address="الشيخ زايد — حي الياسمين"),
        )

        project, created = Project.objects.get_or_create(
            customer=customer, title="شقة 3 غرف — التجمع الخامس",
            defaults=dict(site_address="التجمع الخامس — الحي الأول", status=Project.STATUS_DRAFT,
                          notes="مقاسات مأخوذة على الطبيعة."),
        )
        if created:
            Item.objects.create(project=project, kind=Item.KIND_DOOR, name="باب شقة UPVC",
                                width_mm=900, height_mm=2100, qty=1, opening="door", leaf_count=1,
                                system=system, glass_material=glass_double)
            Item.objects.create(project=project, kind=Item.KIND_WINDOW, name="شباك الصالة",
                                width_mm=1800, height_mm=1400, qty=2, opening="sliding", leaf_count=2,
                                panes_rows=1, panes_cols=2, frame_material=alu, glass_material=glass_clear)
            Item.objects.create(project=project, kind=Item.KIND_WINDOW, name="شباك مطبخ UPVC",
                                width_mm=1000, height_mm=1000, qty=1, opening="casement", leaf_count=1,
                                system=system, glass_material=glass_double)
            Item.objects.create(project=project, kind=Item.KIND_WINDOW, name="شباك سحاب UPVC درفتين",
                                width_mm=1800, height_mm=1500, qty=1, opening="sliding", leaf_count=2,
                                system=system, glass_material=glass_double)
            Item.objects.create(project=project, kind=Item.KIND_WINDOW, name="شباك صالة UPVC (ثابت + ضلفة)",
                                width_mm=1200, height_mm=1500, qty=1, opening="casement",
                                panes_cols=2, fixed_panes=1, system=system, glass_material=glass_double)
            Item.objects.create(project=project, kind=Item.KIND_KITCHEN, name="وحدة أرضية 60",
                                width_mm=600, height_mm=850, depth_mm=600, qty=3, unit_type="base",
                                doors=2, drawers=0, shelves=1, panel_material=panel_white,
                                worktop_material=worktop, back_material=back)
            Item.objects.create(project=project, kind=Item.KIND_KITCHEN, name="وحدة أدراج 60",
                                width_mm=600, height_mm=850, depth_mm=600, qty=1, unit_type="base",
                                doors=0, drawers=3, shelves=0, panel_material=panel_beech,
                                worktop_material=worktop, back_material=back)
            Item.objects.create(project=project, kind=Item.KIND_KITCHEN, name="وحدة حائط 60",
                                width_mm=600, height_mm=700, depth_mm=350, qty=4, unit_type="wall",
                                doors=2, drawers=0, shelves=1, panel_material=panel_white, back_material=back)


        # قطع ألوميتال وكلادنج في نفس المشروع
        Item.objects.get_or_create(project=project, name="شباك ألوميتال سحاب 180×140", defaults=dict(
            kind=Item.KIND_WINDOW, width_mm=1800, height_mm=1400, qty=2, opening="sliding",
            leaf_count=2, panes_cols=2, alu_system=alu_system, glass_material=glass_clear,
            color=colours["رمادي أنثراسيت"]))
        Item.objects.get_or_create(project=project, name="باب ألوميتال مفصلي", defaults=dict(
            kind=Item.KIND_DOOR, width_mm=900, height_mm=2100, opening="door", leaf_count=1,
            alu_system=alu_system, glass_material=glass_clear))
        Item.objects.get_or_create(project=project, name="وجهة كلادنج المدخل", defaults=dict(
            kind=Item.KIND_CLADDING, width_mm=4000, height_mm=3000, qty=1, module_mm=0,
            frame_spacing_mm=600, panel_material=acp, frame_material=cladding_frame,
            color=colours["شامبانيا"]))

        project2, created2 = Project.objects.get_or_create(
            customer=customer2, title="مطبخ فيلا الشيخ زايد",
            defaults=dict(site_address="الشيخ زايد — حي الياسمين", status=Project.STATUS_INVOICED),
        )
        if created2:
            Item.objects.create(project=project2, kind=Item.KIND_KITCHEN, name="وحدة أرضية 80",
                                width_mm=800, height_mm=850, depth_mm=600, qty=2, unit_type="base",
                                doors=2, drawers=1, shelves=1, panel_material=panel_beech,
                                worktop_material=worktop, back_material=back)
            Item.objects.create(project=project2, kind=Item.KIND_KITCHEN, name="وحدة حائط 80",
                                width_mm=800, height_mm=700, depth_mm=350, qty=2, unit_type="wall",
                                doors=2, drawers=0, shelves=1, panel_material=panel_beech, back_material=back)
            invoice = Invoice.objects.create(project=project2, issue_date=timezone.localdate(),
                                             status=Invoice.STATUS_SENT, vat_rate=shop.vat_rate,
                                             discount=Decimal("500"))
            for i, item in enumerate(project2.items.all(), start=1):
                InvoiceLine.objects.create(invoice=invoice,
                                           description=f"{item.name} — {item.width_mm}×{item.height_mm} مم",
                                           qty=item.qty, unit="قطعة", unit_price=item.unit_price, position=i)

        call_command("collectstatic", "--noinput", verbosity=0) if False else None
        self.stdout.write(self.style.SUCCESS("البيانات التجريبية جاهزة."))
