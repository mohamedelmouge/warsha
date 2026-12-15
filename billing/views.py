from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from designs.calc import calculate, spec_from_item
from designs.models import Project
from designs.plan import plan_project

from .forms import InvoiceForm, InvoiceLineForm
from .models import Invoice, InvoiceLine


@login_required
def invoice_list(request):
    return render(request, "billing/invoice_list.html", {"invoices": Invoice.objects.select_related("project__customer")})


@login_required
def invoice_from_project(request, project_pk):
    """يفتح فاتورة من بنود المشروع بسعر كل قطعة محسوب من نفس محرك الحساب."""
    project = get_object_or_404(Project, pk=project_pk)
    existing = project.invoices.first()
    if existing:
        messages.info(request, "المشروع ده ليه فاتورة بالفعل.")
        return redirect("invoice_detail", pk=existing.pk)

    invoice = Invoice.objects.create(
        project=project,
        issue_date=timezone.localdate(),
        status=Invoice.STATUS_DRAFT,
        vat_rate=_vat_rate(),
    )
    plan = plan_project(project)
    position = 0
    for item in project.items.all():
        position += 1
        price = calculate(spec_from_item(item, plan)).unit_price
        InvoiceLine.objects.create(
            invoice=invoice,
            description=f"{item.name} — {item.width_mm}×{item.height_mm} مم",
            qty=item.qty,
            unit="قطعة",
            unit_price=price,
            position=position,
        )
    project.status = Project.STATUS_INVOICED
    project.save(update_fields=["status"])
    messages.success(request, "اتعملت الفاتورة من بنود المشروع. راجع الأسعار قبل الطباعة.")
    return redirect("invoice_detail", pk=invoice.pk)


def _vat_rate():
    from catalog.models import ShopSettings

    return ShopSettings.get().vat_rate


@login_required
def invoice_detail(request, pk):
    invoice = get_object_or_404(Invoice.objects.select_related("project__customer"), pk=pk)
    return render(request, "billing/invoice_detail.html", {
        "invoice": invoice,
        "lines": invoice.lines.all(),
        "line_form": InvoiceLineForm(),
    })


@login_required
def invoice_edit(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    form = InvoiceForm(request.POST or None, instance=invoice)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم تحديث الفاتورة.")
        return redirect("invoice_detail", pk=invoice.pk)
    return render(request, "catalog/form.html", {"form": form, "title": f"فاتورة {invoice.number}"})


@login_required
def invoice_mark_paid(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    if request.method == "POST":
        invoice.status = Invoice.STATUS_PAID
        invoice.save(update_fields=["status"])
        messages.success(request, "تم تسجيل الفاتورة كمدفوعة.")
    return redirect("invoice_detail", pk=invoice.pk)


@login_required
def line_add(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    form = InvoiceLineForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        line = form.save(commit=False)
        line.invoice = invoice
        line.position = invoice.lines.count() + 1
        line.save()
        messages.success(request, "تمت إضافة البند.")
    else:
        messages.error(request, "البند مش مكتمل.")
    return redirect("invoice_detail", pk=invoice.pk)


@login_required
def line_delete(request, pk):
    line = get_object_or_404(InvoiceLine, pk=pk)
    invoice_id = line.invoice_id
    if request.method == "POST":
        line.delete()
        messages.success(request, "تم حذف البند.")
    return redirect("invoice_detail", pk=invoice_id)


@login_required
def invoice_print(request, pk):
    invoice = get_object_or_404(Invoice.objects.select_related("project__customer"), pk=pk)
    return render(request, "billing/invoice_print.html", {"invoice": invoice, "lines": invoice.lines.all()})
