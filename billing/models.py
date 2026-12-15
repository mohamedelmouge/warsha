import time
from decimal import Decimal, ROUND_HALF_UP

from django.db import IntegrityError, OperationalError, models, transaction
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

    ATTEMPTS = 10

    @classmethod
    def _next_number_for(cls, date):
        """أول رقم فاضي للسنة. القراءة والكتابة بيحصلوا في نفس الترانزاكشن."""
        prefix = f"INV-{date.year}-"
        last = (
            cls.objects.filter(number__startswith=prefix)
            .order_by("-number")
            .values_list("number", flat=True)
            .first()
        )
        seq = int(last.rsplit("-", 1)[1]) + 1 if last else 1
        return f"{prefix}{seq:04d}"

    def save(self, *args, **kwargs):
        """يحفظ الفاتورة برقم متسلسل آمن مع أكثر من طلب في نفس اللحظة.

        الرقم بيتقرأ ويتكتب جوه نفس الترانزاكشن. لو اتنين طلبوا في نفس اللحظة،
        واحد بياخد الرقم والتاني بياخد خطأ تكرار على العمود unique، فبيعيد
        المحاولة وياخد الرقم اللي بعده. قفل قاعدة البيانات (SQLite) بيتعالج
        بنفس الطريقة مع انتظار قصير متزايد.
        """
        if self.number:
            return super().save(*args, **kwargs)

        last_error = None
        for attempt in range(self.ATTEMPTS):
            try:
                with transaction.atomic():
                    self.number = self._next_number_for(self.issue_date)
                    return super().save(*args, **kwargs)
            except IntegrityError as exc:
                self.number = ""
                self.pk = None
                if "number" not in str(exc).lower():
                    raise
                last_error = exc
            except OperationalError as exc:
                self.number = ""
                self.pk = None
                last_error = exc
            time.sleep(min(0.02 * (2 ** attempt), 0.4))
        raise last_error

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
