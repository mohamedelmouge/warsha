from decimal import Decimal

from django.db import models


class Material(models.Model):
    """خامة بسعرها: لوح خشب، زجاج، قطاع ألوميتال، سطح عمل..."""

    KIND_PANEL = "panel"
    KIND_GLASS = "glass"
    KIND_FRAME = "frame"
    KIND_WORKTOP = "worktop"
    KIND_BACK = "back"
    KIND_STEEL = "steel"
    KIND_GASKET = "gasket"
    KIND_CHOICES = [
        (KIND_PANEL, "لوح (خشب/MDF)"),
        (KIND_GLASS, "زجاج"),
        (KIND_FRAME, "قطاع / بروفيل"),
        (KIND_STEEL, "حديد تسليح"),
        (KIND_GASKET, "جوان / كاوتش"),
        (KIND_WORKTOP, "سطح عمل (رخام/جرانيت)"),
        (KIND_BACK, "ظهر وخلفيات"),
    ]

    UNIT_M2 = "m2"
    UNIT_M = "m"
    UNIT_PCS = "pcs"
    UNIT_CHOICES = [(UNIT_M2, "م²"), (UNIT_M, "م.ط"), (UNIT_PCS, "قطعة")]

    name = models.CharField("الاسم", max_length=120)
    kind = models.CharField("النوع", max_length=20, choices=KIND_CHOICES)
    unit = models.CharField("وحدة القياس", max_length=10, choices=UNIT_CHOICES, default=UNIT_M2)
    price = models.DecimalField("سعر الوحدة", max_digits=10, decimal_places=2, default=Decimal("0"))
    thickness_mm = models.PositiveIntegerField("السُمك (مم)", default=18)
    profile_width_mm = models.PositiveIntegerField("عرض القطاع (مم)", default=60, help_text="يُستخدم للقطاعات: عرض الإطار المرئي")
    sheet_width_mm = models.PositiveIntegerField("عرض اللوح (مم)", default=2440)
    sheet_height_mm = models.PositiveIntegerField("طول اللوح (مم)", default=1220)
    color = models.CharField("اللون", max_length=40, blank=True)
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["kind", "name"]
        verbose_name = "خامة"
        verbose_name_plural = "الخامات"

    def __str__(self):
        return f"{self.name} ({self.get_unit_display()})"

    @property
    def is_sheet(self):
        return self.kind in (self.KIND_PANEL, self.KIND_BACK)


class Hardware(models.Model):
    """قطعة تُشترى بالعدد أو بالمتر: مفصلة، كالون، مجرى درج..."""

    ROLE_HINGE = "hinge"
    ROLE_HANDLE = "handle"
    ROLE_LOCK = "lock"
    ROLE_ROLLER = "roller"
    ROLE_GASKET = "gasket"
    ROLE_LEG = "leg"
    ROLE_SLIDE = "slide"
    ROLE_PIN = "pin"
    ROLE_ESPAG = "espag"
    ROLE_TILT_GEAR = "tilt_gear"
    ROLE_CHOICES = [
        (ROLE_HINGE, "مفصلة / مسكة"),
        (ROLE_HANDLE, "مقبض / أكرة"),
        (ROLE_LOCK, "كالون / قفل"),
        (ROLE_ESPAG, "إسبانيوليت (قفل متعدد النقاط)"),
        (ROLE_TILT_GEAR, "طقم قلب (تلت آند تيرن)"),
        (ROLE_ROLLER, "بكرة / عجل سحاب"),
        (ROLE_GASKET, "جوان / سيلكون"),
        (ROLE_LEG, "رجل وحدة"),
        (ROLE_SLIDE, "مجرى درج"),
        (ROLE_PIN, "مسند رف"),
    ]

    name = models.CharField("الاسم", max_length=120)
    role = models.CharField("الوظيفة", max_length=20, choices=ROLE_CHOICES)
    unit = models.CharField("الوحدة", max_length=10, choices=Material.UNIT_CHOICES, default=Material.UNIT_PCS)
    price = models.DecimalField("سعر الوحدة", max_digits=10, decimal_places=2, default=Decimal("0"))
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["role", "name"]
        verbose_name = "قطعة إكسسوار"
        verbose_name_plural = "الإكسسوارات"

    def __str__(self):
        return self.name


class ProductTemplate(models.Model):
    """قالب جاهز (فكرة مأخوذة من مكتبات القوالب في البرامج المفتوحة): تفتح القالب وتغيّر المقاس."""

    KIND_DOOR = "door"
    KIND_WINDOW = "window"
    KIND_KITCHEN = "kitchen_unit"
    KIND_CHOICES = [
        (KIND_DOOR, "باب"),
        (KIND_WINDOW, "شباك"),
        (KIND_KITCHEN, "وحدة مطبخ"),
    ]

    name = models.CharField("اسم القالب", max_length=120)
    kind = models.CharField("النوع", max_length=20, choices=KIND_CHOICES)
    width_mm = models.PositiveIntegerField("العرض (مم)")
    height_mm = models.PositiveIntegerField("الارتفاع (مم)")
    depth_mm = models.PositiveIntegerField("العمق (مم)", default=0)
    leaf_count = models.PositiveSmallIntegerField("عدد الضلف", default=1)
    panes_rows = models.PositiveSmallIntegerField("صفوف الزجاج", default=1)
    panes_cols = models.PositiveSmallIntegerField("أعمدة الزجاج", default=1)
    opening = models.CharField("طريقة الفتح", max_length=20, default="fixed")
    unit_type = models.CharField("نوع الوحدة", max_length=20, blank=True)
    doors = models.PositiveSmallIntegerField("عدد الأبواب", default=0)
    drawers = models.PositiveSmallIntegerField("عدد الأدراج", default=0)
    shelves = models.PositiveSmallIntegerField("عدد الأرفف", default=1)
    frame_material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="القطاع")
    glass_material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="الزجاج")
    panel_material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="اللوح")
    worktop_material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="سطح العمل")
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["kind", "name"]
        verbose_name = "قالب منتج"
        verbose_name_plural = "قوالب المنتجات"

    def __str__(self):
        return f"{self.name} — {self.width_mm}×{self.height_mm}"


class Offcut(models.Model):
    """بقية لوح قابلة للاستخدام: الخامة والمقاس، والقص بيستخدمها قبل الألواح الجديدة."""

    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="offcuts", verbose_name="الخامة")
    width_mm = models.PositiveIntegerField("العرض (مم)")
    height_mm = models.PositiveIntegerField("الطول (مم)")
    qty = models.PositiveSmallIntegerField("العدد", default=1)
    note = models.CharField("ملاحظة", max_length=120, blank=True)
    is_active = models.BooleanField("متاحة", default=True)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "بقية لوح"
        verbose_name_plural = "بواقي الألواح"

    def __str__(self):
        return f"{self.material.name} {self.width_mm}×{self.height_mm}"

    @property
    def piece_area_m2(self):
        return Decimal(self.width_mm) * Decimal(self.height_mm) / Decimal(1_000_000)

    @property
    def area_m2(self):
        """مساحة البواقي كلها (المقاس × العدد)."""
        return self.piece_area_m2 * max(1, self.qty)


class ProfileSystem(models.Model):
    """نظام قطاعات UPVC: السلسلة (60/70/80 مم) وقواعد القص والمقاسات بتاعتها.

    الأرقام دي هي اللي بتفرق بين نظام ونظام، وبتتظبط من كتالوج المصنّع.
    """

    name = models.CharField("اسم النظام", max_length=120, help_text="مثال: سلسلة 60 أبيض / Veka Softline 70")
    depth_mm = models.PositiveSmallIntegerField("عمق النظام (مم)", default=60)
    chambers = models.PositiveSmallIntegerField("عدد الغرف", default=3)
    bar_length_mm = models.PositiveIntegerField("طول البارة (مم)", default=6000)
    weld_mm = models.DecimalField("سُمك اللحام لكل طرف (مم)", max_digits=4, decimal_places=1, default=Decimal("3"))
    frame_sightline_mm = models.PositiveSmallIntegerField("عرض الإطار الظاهر (مم)", default=50)
    mullion_mm = models.PositiveSmallIntegerField("عرض القائم/العارضة (مم)", default=64)
    sash_overlap_mm = models.PositiveSmallIntegerField("تراكب الضلفة (مم)", default=16)
    glass_sash_deduction_mm = models.PositiveSmallIntegerField("خصم زجاج الضلفة (مم)", default=86)
    glass_fixed_deduction_mm = models.PositiveSmallIntegerField("خصم الزجاج الثابت (مم)", default=10)
    bead_sash_deduction_mm = models.PositiveSmallIntegerField("خصم بيد الضلفة (مم)", default=76)
    steel_setback_mm = models.PositiveSmallIntegerField("رجوع حديد التسليح (مم)", default=100)
    sliding_sash_width_deduction_mm = models.PositiveSmallIntegerField("تخصيم عرض الدرفة في السحاب (مم)", default=70)
    sliding_sash_height_deduction_mm = models.PositiveSmallIntegerField("تخصيم ارتفاع الدرفة في السحاب (مم)", default=60)
    interlock_overlap_mm = models.PositiveSmallIntegerField("التداخل عند قائم التشابك (مم)", default=50)
    steel_required = models.BooleanField("بيستخدم حديد تسليح", default=True)
    steel_material = models.ForeignKey("Material", null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="+", verbose_name="حديد التسليح",
                                       limit_choices_to={"kind": "steel"})
    frame_gasket = models.ForeignKey("Material", null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="+", verbose_name="جوان الإطار",
                                     limit_choices_to={"kind": "gasket"})
    sash_gasket = models.ForeignKey("Material", null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+", verbose_name="جوان الضلفة",
                                    limit_choices_to={"kind": "gasket"})
    glazing_gasket = models.ForeignKey("Material", null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="+", verbose_name="جوان الزجاج",
                                       limit_choices_to={"kind": "gasket"})
    notes = models.CharField("ملاحظات", max_length=200, blank=True)
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "نظام قطاعات UPVC"
        verbose_name_plural = "أنظمة قطاعات UPVC"

    def __str__(self):
        return f"{self.name} ({self.depth_mm} مم)"


class Profile(models.Model):
    """قطاع واحد داخل النظام: إطار، ضلفة، قائم، بيد — بسعره بالمتر."""

    KIND_FRAME = "frame"
    KIND_SASH = "sash"
    KIND_MULLION = "mullion"
    KIND_BEAD = "bead"
    KIND_CHOICES = [
        (KIND_FRAME, "إطار"),
        (KIND_SASH, "ضلفة"),
        (KIND_MULLION, "قائم/عارضة"),
        (KIND_BEAD, "بيد زجاج"),
    ]

    system = models.ForeignKey(ProfileSystem, on_delete=models.CASCADE, related_name="profiles", verbose_name="النظام")
    kind = models.CharField("النوع", max_length=20, choices=KIND_CHOICES)
    name = models.CharField("اسم القطاع", max_length=120)
    price_per_m = models.DecimalField("سعر المتر", max_digits=10, decimal_places=2, default=Decimal("0"))
    sightline_mm = models.PositiveSmallIntegerField("العرض الظاهر (مم)", default=0)
    has_steel = models.BooleanField("فيه تجويف للحديد", default=True)
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["system", "kind", "name"]
        verbose_name = "قطاع UPVC"
        verbose_name_plural = "قطاعات UPVC"

    def __str__(self):
        return f"{self.name} — {self.system.name}"


class ShopSettings(models.Model):
    """إعدادات الورشة: تظهر على الفاتورة وتُستخدم في الحساب."""

    shop_name = models.CharField("اسم الورشة", max_length=120, default="ورشة النجارة")
    phone = models.CharField("الهاتف", max_length=40, blank=True)
    address = models.CharField("العنوان", max_length=200, blank=True)
    currency = models.CharField("العملة", max_length=20, default="جنيه")
    vat_rate = models.DecimalField("نسبة الضريبة %", max_digits=5, decimal_places=2, default=Decimal("14"))
    labor_rate_m2 = models.DecimalField("مصنعية المتر المربع", max_digits=10, decimal_places=2, default=Decimal("150"))
    waste_percent = models.DecimalField("نسبة الهالك المحسوبة %", max_digits=5, decimal_places=2, default=Decimal("8"))
    margin_percent = models.DecimalField("هامش ربح %", max_digits=5, decimal_places=2, default=Decimal("0"),
                                         help_text="بيتضاف على التكلفة في آخر الحساب")

    class Meta:
        verbose_name = "إعدادات الورشة"
        verbose_name_plural = "إعدادات الورشة"

    def __str__(self):
        return self.shop_name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
