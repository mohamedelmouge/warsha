from decimal import Decimal, ROUND_HALF_UP

from django.db import models, transaction
from django.urls import reverse

from designs.models import Project


def money(value):
    return Decimal(value).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class Invoice(models.Model):
    STATUS_DRAFT = "draft"
    STATUS_SENT = "sent"
    STATUS_PAID = "paid"
    STATUS_CHOICES = [
        (STATUS_DRAFT, "مسودة"),
        (STATUS_SENT, "مرسلة"),
        (STATUS_PAID, "مدفوعة"),
    ]

    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="invoices", verbose_name="المشروع")
    number = models.CharField("رقم الفاتورة", max_length=30, unique=True, blank=True)
    issue_date = models.DateField("تاريخ الإصدار")
    due_date = models.DateField("تاريخ الاستحقاق", null=True, blank=True)
    status = models.CharField("الحالة", max_length=10, choices=STATUS_CHOICES, default=STATUS_DRAFT)
    vat_rate = models.DecimalField("نسبة الضريبة %", max_digits=5, decimal_places=2, default=Decimal("14"))
    discount = models.DecimalField("خصم", max_digits=10, decimal_places=2, default=Decimal("0"))
    notes = models.TextField("ملاحظات", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-issue_date", "-id"]
        verbose_name = "فاتورة"
        verbose_name_plural = "الفواتير"

    def __str__(self):
        return self.number or f"فاتورة {self.pk}"

    def get_absolute_url(self):
        return reverse("invoice_detail", args=[self.pk])

    @classmethod
    def next_number(cls, date):
        prefix = f"INV-{date.year}-"
        with transaction.atomic():
            last = cls.objects.filter(number__startswith=prefix).order_by("-number").first()
            seq = int(last.number.rsplit("-", 1)[1]) + 1 if last else 1
        return f"{prefix}{seq:04d}"

    def save(self, *args, **kwargs):
        if not self.number:
            self.number = self.next_number(self.issue_date)
        super().save(*args, **kwargs)

    @property
    def subtotal(self):
        return money(sum((line.total for line in self.lines.all()), Decimal("0")))

    @property
    def discount_value(self):
        return money(min(self.discount, self.subtotal))

    @property
    def taxable(self):
        return money(self.subtotal - self.discount_value)

    @property
    def vat_value(self):
        return money(self.taxable * self.vat_rate / Decimal("100"))

    @property
    def total(self):
        return money(self.taxable + self.vat_value)

    @property
    def total_in_words(self):
        from .words import tafqeet

        return tafqeet(self.total, currency="جنيهًا مصريًا")


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField("البيان", max_length=200)
    qty = models.DecimalField("الكمية", max_digits=8, decimal_places=2, default=1)
    unit_price = models.DecimalField("سعر الوحدة", max_digits=10, decimal_places=2, default=Decimal("0"))
    unit = models.CharField("الوحدة", max_length=20, default="قطعة")
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "بند فاتورة"
        verbose_name_plural = "بنود الفاتورة"

    def __str__(self):
        return self.description

    @property
    def total(self):
        return money(self.unit_price * self.qty)
