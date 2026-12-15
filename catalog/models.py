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
    KIND_CLADDING = "cladding"
    KIND_CHOICES = [
        (KIND_PANEL, "لوح (خشب/MDF)"),
        (KIND_GLASS, "زجاج"),
        (KIND_FRAME, "قطاع / بروفيل"),
        (KIND_STEEL, "حديد تسليح"),
        (KIND_GASKET, "جوان / كاوتش"),
        (KIND_WORKTOP, "سطح عمل (رخام/جرانيت)"),
        (KIND_BACK, "ظهر وخلفيات"),
        (KIND_CLADDING, "لوح كلادنج (ACP)"),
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
        return self.kind in (self.KIND_PANEL, self.KIND_BACK, self.KIND_CLADDING)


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
    ROLE_CORNER = "corner"
    ROLE_WOOL = "wool"
    ROLE_RIVET = "rivet"
    ROLE_SILICONE = "silicone"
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
        (ROLE_CORNER, "كورنر / زاوية تجميع"),
        (ROLE_WOOL, "سلك/شعر عزل (وول بايل)"),
        (ROLE_RIVET, "برشام / كليبس تثبيت"),
        (ROLE_SILICONE, "سيلكون / كاوتش تعبئة"),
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
    """نظام قطاعات UPVC: السلسلة (60/70/80 مم)، البارة، والتسليح.

    أرقام القص والتخصيمة مش هنا: دي في CutRule، صف لكل نوع منتج، عشان تتعدل من
    الشاشة من غير ما الكود يتغيّر.
    """

    name = models.CharField("اسم النظام", max_length=120, help_text="مثال: سلسلة 60 أبيض / Veka Softline 70")
    depth_mm = models.PositiveSmallIntegerField("عمق النظام (مم)", default=60)
    chambers = models.PositiveSmallIntegerField("عدد الغرف", default=3)
    bar_length_mm = models.PositiveIntegerField("طول البارة (مم)", default=6000)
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


class AluSystem(models.Model):
    """نظام قطاعات ألوميتال (جومبو، تانجو، PS...): العمق، البارة، وطريقة التسعير.

    التخصيمة (خصومات الحلق والدرفة والتشابك) في CutRule، صف لكل نوع منتج.
    """

    PRICE_PER_M = "m"
    PRICE_PER_KG = "kg"
    PRICE_BASIS_CHOICES = [
        (PRICE_PER_M, "بالمتر الطولي"),
        (PRICE_PER_KG, "بالكيلو (وزن × سعر الكيلو)"),
    ]

    name = models.CharField("اسم النظام", max_length=120, help_text="مثال: جومبو سحاب / تانجو / PS")
    depth_mm = models.PositiveSmallIntegerField("عمق النظام (مم)", default=90)
    bar_length_mm = models.PositiveIntegerField("طول البارة (مم)", default=6000)
    price_basis = models.CharField("طريقة تسعير القطاع", max_length=4, choices=PRICE_BASIS_CHOICES, default=PRICE_PER_M,
                                   help_text="لو مورّدك بيبيع بالكيلو، اختار بالكيلو واملأ الوزن لكل قطاع.")
    glazing_gasket = models.ForeignKey("Material", null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="+", verbose_name="جوان الزجاج",
                                       limit_choices_to={"kind": "gasket"})
    notes = models.CharField("ملاحظات", max_length=200, blank=True)
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "نظام قطاعات ألوميتال"
        verbose_name_plural = "أنظمة قطاعات الألوميتال"

    def __str__(self):
        return f"{self.name} ({self.depth_mm} مم)"


class AluProfile(models.Model):
    """قطاع ألوميتال واحد داخل النظام: حلق، درفة، مجرى، تشابك، بيد — بسعره ووزنه."""

    KIND_FRAME = "frame"
    KIND_SASH = "sash"
    KIND_TRACK = "track"
    KIND_INTERLOCK = "interlock"
    KIND_MULLION = "mullion"
    KIND_BEAD = "bead"
    KIND_CHOICES = [
        (KIND_FRAME, "حلق (إطار)"),
        (KIND_SASH, "درفة (ضلفة)"),
        (KIND_TRACK, "مجرى"),
        (KIND_INTERLOCK, "قائم تشابك"),
        (KIND_MULLION, "قائم/عارضة"),
        (KIND_BEAD, "بيد زجاج"),
    ]

    system = models.ForeignKey(AluSystem, on_delete=models.CASCADE, related_name="profiles", verbose_name="النظام")
    kind = models.CharField("النوع", max_length=20, choices=KIND_CHOICES)
    name = models.CharField("اسم القطاع", max_length=120)
    price_per_m = models.DecimalField("سعر المتر", max_digits=10, decimal_places=2, default=Decimal("0"))
    weight_kg_per_m = models.DecimalField("وزن المتر (كجم)", max_digits=6, decimal_places=3, default=Decimal("0"))
    price_per_kg = models.DecimalField("سعر الكيلو", max_digits=10, decimal_places=2, default=Decimal("0"))
    sightline_mm = models.PositiveSmallIntegerField("العرض الظاهر (مم)", default=0)
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["system", "kind", "name"]
        verbose_name = "قطاع ألوميتال"
        verbose_name_plural = "قطاعات الألوميتال"

    def __str__(self):
        return f"{self.name} — {self.system.name}"

    @property
    def effective_price_per_m(self):
        """سعر المتر الفعلي حسب طريقة تسعير المورّد: بالمتر أو بالكيلو."""
        if self.system.price_basis == AluSystem.PRICE_PER_KG:
            return (self.weight_kg_per_m or Decimal("0")) * (self.price_per_kg or Decimal("0"))
        return self.price_per_m


class Color(models.Model):
    """لون قطاع أو لوح، وفرق سعره: أبيض هو الأساس، والباقي بيتضاف بنسبة على الخامة."""

    name = models.CharField("اسم اللون", max_length=60, unique=True)
    code = models.CharField("كود اللون", max_length=30, blank=True, help_text="كود المورّد أو رقم اللون (RAL مثلاً)")
    hex_code = models.CharField("اللون على الشاشة", max_length=9, blank=True, help_text="مثال: #f2f2f0")
    surcharge_percent = models.DecimalField("فرق السعر %", max_digits=6, decimal_places=2, default=Decimal("0"),
                                            help_text="بيتضاف على تكلفة القطاعات أو الألواح. أبيض = صفر.")
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["surcharge_percent", "name"]
        verbose_name = "لون"
        verbose_name_plural = "الألوان"

    def __str__(self):
        if self.surcharge_percent:
            return f"{self.name} (+{self.surcharge_percent}%)"
        return self.name


class CutRule(models.Model):
    """تخصيمة: صف لكل نظام ولكل نوع منتج، وكل الأرقام اللي الحساب بيقراها.

    مفيش رقم لقطاع معيّن جوه الكود: الحساب بياخد الصف ده من الداتا بيز، ولو مش
    موجود بيقول للناس إن التخصيمة ناقصة بدل ما يخمّن.
    """

    FAMILY_UPVC = "upvc"
    FAMILY_ALU = "alu"
    FAMILY_CHOICES = [(FAMILY_UPVC, "UPVC"), (FAMILY_ALU, "ألوميتال")]

    PT_FIXED = "fixed"
    PT_CASEMENT = "casement"
    PT_TILT_TURN = "tilt_turn"
    PT_DOOR = "door"
    PT_SLIDING = "sliding"
    PRODUCT_TYPE_CHOICES = [
        (PT_FIXED, "ثابت"),
        (PT_CASEMENT, "ضلفة مفصلية (فتح عادي)"),
        (PT_TILT_TURN, "قلب وتفتيح"),
        (PT_DOOR, "باب"),
        (PT_SLIDING, "سحاب"),
    ]

    family = models.CharField("العائلة", max_length=10, choices=FAMILY_CHOICES, default=FAMILY_UPVC)
    upvc_system = models.ForeignKey(ProfileSystem, null=True, blank=True, on_delete=models.CASCADE,
                                    related_name="cut_rules", verbose_name="نظام UPVC")
    alu_system = models.ForeignKey(AluSystem, null=True, blank=True, on_delete=models.CASCADE,
                                   related_name="cut_rules", verbose_name="نظام ألوميتال")
    product_type = models.CharField("نوع المنتج", max_length=20, choices=PRODUCT_TYPE_CHOICES)
    name = models.CharField("اسم التخصيمة", max_length=120, blank=True,
                            help_text="اختياري: اسم الموديل عند المورّد")

    # أرقام مشتركة (مم)
    frame_sightline_mm = models.PositiveSmallIntegerField("عرض الحلق الظاهر (مم)", default=0)
    mullion_mm = models.PositiveSmallIntegerField("عرض القائم/العارضة (مم)", default=0)
    sash_overlap_mm = models.PositiveSmallIntegerField("زيادة الدرفة عن الفتحة (مم)", default=0)
    glass_sash_deduction_mm = models.PositiveSmallIntegerField("خصم زجاج الدرفة (مم)", default=0)
    glass_fixed_deduction_mm = models.PositiveSmallIntegerField("خصم الزجاج الثابت (مم)", default=0)
    bead_sash_deduction_mm = models.PositiveSmallIntegerField("خصم بيد الدرفة (مم)", default=0)
    # سحاب
    sliding_sash_width_deduction_mm = models.PositiveSmallIntegerField("تخصيم عرض الدرفة في السحاب (مم)", default=0)
    sliding_sash_height_deduction_mm = models.PositiveSmallIntegerField("تخصيم ارتفاع الدرفة في السحاب (مم)", default=0)
    interlock_overlap_mm = models.PositiveSmallIntegerField("التداخل عند التشابك (مم)", default=0)
    # UPVC
    weld_mm = models.DecimalField("سُمك اللحام لكل طرف (مم)", max_digits=4, decimal_places=1, default=Decimal("0"))
    steel_setback_mm = models.PositiveSmallIntegerField("رجوع حديد التسليح (مم)", default=0)
    # ألوميتال
    track_mm = models.PositiveSmallIntegerField("عرض المجرى (مم)", default=0)
    corner_cleats_per_corner = models.PositiveSmallIntegerField("كورنر لكل زاوية", default=0)

    notes = models.CharField("ملاحظات", max_length=200, blank=True)
    is_active = models.BooleanField("متاح", default=True)

    class Meta:
        ordering = ["family", "product_type"]
        verbose_name = "تخصيمة (صف قواعد القص)"
        verbose_name_plural = "التخصيمات (قواعد القص)"
        constraints = [
            models.UniqueConstraint(fields=["upvc_system", "product_type"], name="uniq_upvc_cut_rule"),
            models.UniqueConstraint(fields=["alu_system", "product_type"], name="uniq_alu_cut_rule"),
        ]

    def __str__(self):
        system = self.upvc_system or self.alu_system
        return f"{system} — {self.get_product_type_display()}"

    @property
    def system(self):
        return self.upvc_system or self.alu_system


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
