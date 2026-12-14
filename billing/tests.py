from decimal import Decimal

from django.test import TestCase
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
