from decimal import Decimal

from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from billing.models import Invoice, InvoiceLine
from billing.words import integer_words, tafqeet
from designs.models import Customer, Project


class TafqeetTests(TestCase):
    def test_basic_numbers(self):
        self.assertEqual(integer_words(0), "صفر")
        self.assertEqual(integer_words(1250), "ألف ومائتان وخمسون")
        self.assertEqual(integer_words(2026), "ألفان وستة وعشرون")
        self.assertEqual(integer_words(1_000_000), "مليون")

    def test_full_sentence(self):
        text = tafqeet(Decimal("1250.50"))
        self.assertTrue(text.startswith("فقط ألف ومائتان وخمسون"))
        self.assertIn("قرشًا", text)
        self.assertTrue(text.endswith("لا غير"))


class InvoiceTests(TestCase):
    def setUp(self):
        customer = Customer.objects.create(name="عميل")
        self.project = Project.objects.create(customer=customer, title="مشروع")

    def test_numbering_is_sequential_per_year(self):
        first = Invoice.objects.create(project=self.project, issue_date=timezone.localdate())
        second = Invoice.objects.create(project=self.project, issue_date=timezone.localdate())
        year = timezone.localdate().year
        self.assertEqual(first.number, f"INV-{year}-0001")
        self.assertEqual(second.number, f"INV-{year}-0002")

    def test_totals_with_discount_and_vat(self):
        invoice = Invoice.objects.create(project=self.project, issue_date=timezone.localdate(),
                                         vat_rate=Decimal("14"), discount=Decimal("100"))
        InvoiceLine.objects.create(invoice=invoice, description="بند", qty=2, unit_price=Decimal("500"))
        self.assertEqual(invoice.subtotal, Decimal("1000.00"))
        self.assertEqual(invoice.taxable, Decimal("900.00"))
        self.assertEqual(invoice.vat_value, Decimal("126.00"))
        self.assertEqual(invoice.total, Decimal("1026.00"))

    def test_discount_cannot_exceed_subtotal(self):
        invoice = Invoice.objects.create(project=self.project, issue_date=timezone.localdate(),
                                         discount=Decimal("5000"))
        InvoiceLine.objects.create(invoice=invoice, description="بند", qty=1, unit_price=Decimal("100"))
        self.assertEqual(invoice.taxable, Decimal("0.00"))
        self.assertEqual(invoice.total, Decimal("0.00"))


class InvoiceNumberRetryTests(TestCase):
    def test_retries_when_the_number_is_already_taken(self):
        """لو الرقم اتاخد في نفس اللحظة، الفاتورة بتعيد المحاولة وتاخد الرقم اللي بعده."""
        from unittest import mock

        customer = Customer.objects.create(name="عميل")
        project = Project.objects.create(customer=customer, title="مشروع")
        today = timezone.localdate()
        first = Invoice.objects.create(project=project, issue_date=today)

        original = Invoice._next_number_for.__func__
        calls = {"count": 0}

        def flaky(cls, date):
            calls["count"] += 1
            if calls["count"] == 1:
                return first.number  # تصادم مقصود مرة واحدة
            return original(cls, date)

        with mock.patch.object(Invoice, "_next_number_for", classmethod(flaky)):
            second = Invoice.objects.create(project=project, issue_date=today)

        self.assertNotEqual(second.number, first.number)
        self.assertEqual(calls["count"], 2)
        self.assertEqual(Invoice.objects.count(), 2)


class InvoiceNumberingConcurrencyTests(TransactionTestCase):
    """رقم الفاتورة لازم يفضل متسلسل ومفيش رقم يتكرر لو أكتر من طلب في نفس اللحظة."""

    def test_eight_simultaneous_invoices_get_distinct_numbers(self):
        import threading
        import time

        from django.db import connection
        from django.db.models.signals import pre_save

        # بنبطّأ الكتابة شوية جوه كل حفظ، عشان نوسّع الفترة اللي ممكن يحصل فيها
        # تصادم حقيقي بين طلبين. من غير كده الطلبات بتخلص بسرعة فالصدفة بتخفي العيب.
        def slow_pre_save(sender, instance, **kwargs):
            time.sleep(0.01)

        pre_save.connect(slow_pre_save, sender=Invoice)
        self.addCleanup(pre_save.disconnect, slow_pre_save, Invoice)

        customer = Customer.objects.create(name="عميل")
        project = Project.objects.create(customer=customer, title="مشروع")
        today = timezone.localdate()
        threads_count = 8

        barrier = threading.Barrier(threads_count)
        numbers = []
        errors = []
        lock = threading.Lock()

        def worker():
            try:
                barrier.wait(timeout=10)
                invoice = Invoice.objects.create(project=project, issue_date=today)
                with lock:
                    numbers.append(invoice.number)
            except Exception as exc:  # noqa: BLE001 - بنسجل أي فشل عشان الاختبار يورينا هو
                with lock:
                    errors.append(repr(exc))
            finally:
                connection.close()

        threads = [threading.Thread(target=worker) for _ in range(threads_count)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertEqual(errors, [], f"فيه طلبات فشلت: {errors}")
        self.assertEqual(len(numbers), threads_count)
        self.assertEqual(len(set(numbers)), threads_count, f"فيه أرقام مكررة: {sorted(numbers)}")
        self.assertEqual(Invoice.objects.count(), threads_count)

        prefix = f"INV-{today.year}-"
        self.assertTrue(all(n.startswith(prefix) for n in numbers), numbers)
        sequences = sorted(int(n.rsplit("-", 1)[1]) for n in numbers)
        self.assertEqual(sequences, list(range(1, threads_count + 1)), "فيه رقم ضاع في النص")
