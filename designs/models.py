from decimal import Decimal

from django.db import models
from django.urls import reverse

from catalog.models import AluSystem, Color, Hardware, Material, ProductTemplate, ProfileSystem


class Customer(models.Model):
    name = models.CharField("الاسم", max_length=120)
    phone = models.CharField("الهاتف", max_length=40, blank=True)
    email = models.EmailField("البريد", blank=True)
    address = models.CharField("العنوان", max_length=200, blank=True)
    notes = models.TextField("ملاحظات", blank=True)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "عميل"
        verbose_name_plural = "العملاء"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("customer_detail", args=[self.pk])


class Project(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_APPROVED = "approved"
    STATUS_INVOICED = "invoiced"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "عرض سعر"),
        (STATUS_APPROVED, "معتمد"),
        (STATUS_INVOICED, "اتعملت فاتورة"),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="projects", verbose_name="العميل")
    title = models.CharField("اسم المشروع", max_length=150)
    site_address = models.CharField("عنوان التركيب", max_length=200, blank=True)
    status = models.CharField("الحالة", max_length=20, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    notes = models.TextField("ملاحظات", blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "مشروع"
        verbose_name_plural = "المشاريع"

    def __str__(self):
        return f"{self.title} — {self.customer.name}"

    def get_absolute_url(self):
        return reverse("project_detail", args=[self.pk])

    @property
    def subtotal(self):
        """مجموع أسعار القطع بالهالك الحقيقي من خطة القص (designs/plan.py)."""
        from .calc import calculate_item
        from .plan import plan_project

        plan = plan_project(self)
        total = Decimal("0")
        for item in self.items.select_related(
            "panel_material", "back_material", "frame_material", "glass_material", "worktop_material"
        ):
            total += calculate_item(item, plan).unit_price * item.qty
        return total

    @property
    def kitchen_items(self):
        return [i for i in self.items.all() if i.kind == Item.KIND_KITCHEN]


class Item(models.Model):
    KIND_DOOR = "door"
    KIND_WINDOW = "window"
    KIND_KITCHEN = "kitchen_unit"
    KIND_CLADDING = "cladding"
    KIND_CHOICES = [
        (KIND_DOOR, "باب"),
        (KIND_WINDOW, "شباك"),
        (KIND_KITCHEN, "وحدة مطبخ"),
        (KIND_CLADDING, "كلادنج (وجهة)"),
    ]

    UNIT_BASE = "base"
    UNIT_WALL = "wall"
    UNIT_TALL = "tall"
    UNIT_CHOICES = [
        (UNIT_BASE, "أرضية"),
        (UNIT_WALL, "حائط"),
        (UNIT_TALL, "وحدة طويلة"),
    ]

    OPENING_CHOICES = [
        ("fixed", "ثابت"),
        ("casement", "ضلفة عادية (مفصلية)"),
        ("tilt_turn", "قلب وتفتيح"),
        ("sliding", "سحاب"),
        ("double", "ضلفتين (باب)"),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="items", verbose_name="المشروع")
    kind = models.CharField("النوع", max_length=20, choices=KIND_CHOICES)
    name = models.CharField("الوصف", max_length=150)
    template = models.ForeignKey(ProductTemplate, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="القالب")

    width_mm = models.PositiveIntegerField("العرض (مم)")
    height_mm = models.PositiveIntegerField("الارتفاع (مم)")
    depth_mm = models.PositiveIntegerField("العمق (مم)", default=0)
    qty = models.PositiveSmallIntegerField("العدد", default=1)

    leaf_count = models.PositiveSmallIntegerField("عدد الضلف", default=1)
    panes_rows = models.PositiveSmallIntegerField("صفوف الزجاج", default=1)
    panes_cols = models.PositiveSmallIntegerField("أعمدة الزجاج", default=1)
    opening = models.CharField("طريقة الفتح", max_length=20, choices=OPENING_CHOICES, default="fixed")

    unit_type = models.CharField("نوع الوحدة", max_length=20, choices=UNIT_CHOICES, blank=True)
    doors = models.PositiveSmallIntegerField("عدد الأبواب", default=0)
    drawers = models.PositiveSmallIntegerField("عدد الأدراج", default=0)
    shelves = models.PositiveSmallIntegerField("عدد الأرفف", default=1)

    system = models.ForeignKey(ProfileSystem, null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="+", verbose_name="نظام قطاعات UPVC",
                               help_text="لو مختار، الحساب بيستخدم قواعد النظام ده (قص UPVC).")
    alu_system = models.ForeignKey(AluSystem, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+", verbose_name="نظام قطاعات ألوميتال",
                                   help_text="لو مختار، الحساب بيستخدم تخصيمة الألوميتال (قص من غير لحام).")
    module_mm = models.PositiveIntegerField("عرض شريحة الكلادنج (مم)", default=0,
                                            help_text="صفر = عرض اللوح نفسه. الكلادنج بيتقسم شرايح بالعرض ده.")
    frame_spacing_mm = models.PositiveIntegerField("مسافة القوائم الرأسية للكلادنج (مم)", default=600)
    fixed_panes = models.PositiveSmallIntegerField("عدد الضلف الثابتة", default=0,
                                                   help_text="من أول الفتحات: دي مش بتتفتح وملهاش إكسسوار.")
    color = models.ForeignKey(Color, null=True, blank=True, on_delete=models.SET_NULL, related_name="+",
                               verbose_name="اللون",
                               help_text="لون القطاع أو اللوح، وفرق سعره بيتحسب من الألوان.")
    frame_material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="القطاع")
    glass_material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="الزجاج")
    panel_material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="اللوح")
    worktop_material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="سطح العمل")
    back_material = models.ForeignKey(Material, null=True, blank=True, on_delete=models.SET_NULL, related_name="+", verbose_name="الظهر")
    notes = models.CharField("ملاحظات", max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        verbose_name = "قطعة"
        verbose_name_plural = "القطع"

    def __str__(self):
        return f"{self.name} ({self.width_mm}×{self.height_mm})"

    def get_absolute_url(self):
        return reverse("item_detail", args=[self.pk])

    @property
    def unit_price(self):
        from .calc import calculate_item
        from .plan import plan_project

        return calculate_item(self, plan_project(self.project)).unit_price

    @property
    def total(self):
        return self.unit_price * self.qty

    @property
    def area_m2(self):
        return Decimal(self.width_mm) * Decimal(self.height_mm) / Decimal(1_000_000)

    def apply_defaults(self):
        """يملأ المقاسات والخامات الناقصة حسب النوع، من القالب أو من إعدادات الورشة."""
        if self.kind == self.KIND_CLADDING:
            self.frame_spacing_mm = self.frame_spacing_mm or 600
        elif self.kind == self.KIND_KITCHEN:
            self.unit_type = self.unit_type or self.UNIT_BASE
            if self.unit_type == self.UNIT_BASE:
                self.height_mm = self.height_mm or 850
                self.depth_mm = self.depth_mm or 600
            elif self.unit_type == self.UNIT_WALL:
                self.height_mm = self.height_mm or 700
                self.depth_mm = self.depth_mm or 350
            else:
                self.height_mm = self.height_mm or 2100
                self.depth_mm = self.depth_mm or 600
        else:
            self.opening = self.opening or "fixed"
            self.leaf_count = self.leaf_count or 1

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.width_mm and self.width_mm < 200:
            raise ValidationError({"width_mm": "أقل عرض مقبول 200 مم."})
        if self.height_mm and self.height_mm < 200:
            raise ValidationError({"height_mm": "أقل ارتفاع مقبول 200 مم."})
        if self.system_id and self.alu_system_id:
            raise ValidationError({"alu_system": "القطعة تبقى يا UPVC يا ألوميتال، مش الاتنين مع بعض."})
        if self.kind == self.KIND_KITCHEN:
            if self.width_mm and self.width_mm < 200:
                raise ValidationError({"width_mm": "أقل عرض للوحدة 200 مم."})
            if self.doors and self.doors > 4:
                raise ValidationError({"doors": "أقصى عدد أبواب في الوحدة 4."})

    def save(self, *args, **kwargs):
        self.apply_defaults()
        super().save(*args, **kwargs)


class ItemHardware(models.Model):
    """إكسسوار مضاف يدويًا على القطعة فوق اللي الحساب بيحسبه تلقائيًا."""

    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="extra_hardware")
    hardware = models.ForeignKey(Hardware, on_delete=models.PROTECT, verbose_name="الإكسسوار")
    qty = models.DecimalField("الكمية", max_digits=8, decimal_places=2, default=1)

    class Meta:
        verbose_name = "إكسسوار إضافي"
        verbose_name_plural = "إكسسوارات إضافية"

    def __str__(self):
        return f"{self.hardware} × {self.qty}"

    @property
    def total(self):
        return self.hardware.price * self.qty
