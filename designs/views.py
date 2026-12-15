from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render

from catalog.models import Material, ProductTemplate

from .calc import calculate, spec_from_item
from .drawing import frame_svg, kitchen_plan_svg, kitchen_svg, sheet_svg
from .forms import CustomerForm, ItemForm, ProjectForm
from .models import Customer, Item, Project
from .nesting import Piece, nest, summary


@login_required
def dashboard(request):
    projects = Project.objects.select_related("customer")[:8]
    total_quoted = sum((p.subtotal for p in Project.objects.all()), Decimal("0"))
    return render(request, "designs/dashboard.html", {
        "projects": projects,
        "customers_count": Customer.objects.count(),
        "projects_count": Project.objects.count(),
        "items_count": Item.objects.count(),
        "total_quoted": total_quoted,
    })


@login_required
def customer_list(request):
    return render(request, "designs/customer_list.html", {"customers": Customer.objects.all()})


@login_required
def customer_edit(request, pk=None):
    instance = get_object_or_404(Customer, pk=pk) if pk else None
    form = CustomerForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        customer = form.save()
        messages.success(request, "تم حفظ العميل.")
        return redirect("customer_detail", pk=customer.pk)
    return render(request, "catalog/form.html", {"form": form, "title": "عميل"})


@login_required
def customer_detail(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    return render(request, "designs/customer_detail.html", {
        "customer": customer,
        "projects": customer.projects.all(),
    })


@login_required
def project_list(request):
    return render(request, "designs/project_list.html", {"projects": Project.objects.select_related("customer")})


@login_required
def project_edit(request, pk=None):
    instance = get_object_or_404(Project, pk=pk) if pk else None
    initial = {}
    customer_id = request.GET.get("customer")
    if customer_id and not instance:
        initial["customer"] = customer_id
    form = ProjectForm(request.POST or None, instance=instance, initial=initial)
    if request.method == "POST" and form.is_valid():
        project = form.save()
        messages.success(request, "تم حفظ المشروع.")
        return redirect("project_detail", pk=project.pk)
    return render(request, "catalog/form.html", {"form": form, "title": "مشروع"})


def _item_rows(project):
    rows = []
    for item in project.items.select_related(
        "frame_material", "glass_material", "panel_material", "worktop_material", "back_material"
    ):
        calc = calculate(spec_from_item(item))
        rows.append({"item": item, "calc": calc})
    return rows


@login_required
def project_detail(request, pk):
    project = get_object_or_404(Project.objects.select_related("customer"), pk=pk)
    rows = _item_rows(project)
    kitchen = [i for i in project.items.all() if i.kind == Item.KIND_KITCHEN]
    total = sum((r["item"].total for r in rows), Decimal("0"))
    return render(request, "designs/project_detail.html", {
        "project": project,
        "rows": rows,
        "total": total,
        "plan_svg": kitchen_plan_svg(kitchen) if kitchen else "",
    })


@login_required
def item_edit(request, project_pk, pk=None):
    project = get_object_or_404(Project, pk=project_pk)
    instance = get_object_or_404(Item, pk=pk) if pk else None
    form = ItemForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        item = form.save(commit=False)
        item.project = project
        item.save()
        messages.success(request, "تم حفظ القطعة وحساب سعرها.")
        return redirect("item_detail", pk=item.pk)
    return render(request, "designs/item_form.html", {
        "form": form,
        "project": project,
        "item": instance,
        "templates": ProductTemplate.objects.filter(is_active=True),
    })


@login_required
def item_detail(request, pk):
    item = get_object_or_404(Item.objects.select_related("project__customer"), pk=pk)
    spec = spec_from_item(item)
    calc = calculate(spec)
    svg = kitchen_svg(spec, item.name) if item.kind == Item.KIND_KITCHEN else frame_svg(spec, calc, item.name)
    return render(request, "designs/item_detail.html", {
        "item": item,
        "spec": spec,
        "calc": calc,
        "svg": svg,
    })


@login_required
def project_cutlist(request, pk):
    project = get_object_or_404(Project, pk=pk)
    by_material = {}
    for item in project.items.select_related("frame_material", "panel_material", "back_material"):
        calc = calculate(spec_from_item(item))
        for part in calc.parts:
            key = (part.material_pk, part.material, part.thickness_mm)
            by_material.setdefault(key, []).append(
                Piece(f"{part.name} — {item.name[:18]}", part.width_mm, part.height_mm, part.qty * item.qty)
            )

    groups = []
    materials = {m.pk: m for m in Material.objects.all()}
    for (pk_mat, name, thickness), pieces in by_material.items():
        material = materials.get(pk_mat)
        sheet_w = material.sheet_width_mm if material else 2440
        sheet_h = material.sheet_height_mm if material else 1220
        sheets, too_big = nest(pieces, sheet_w, sheet_h)
        groups.append({
            "material": name,
            "thickness": thickness,
            "sheets": sheets,
            "summary": summary(sheets, too_big),
            "sheet_svgs": [sheet_svg(s) for s in sheets],
            "sheet_size": f"{sheet_w}×{sheet_h}",
            "pieces": pieces,
        })
    return render(request, "designs/cutlist.html", {"project": project, "groups": groups})


@login_required
def item_delete(request, pk):
    item = get_object_or_404(Item, pk=pk)
    project = item.project
    if request.method == "POST":
        item.delete()
        messages.success(request, "تم حذف القطعة.")
    return redirect("project_detail", pk=project.pk)


def demo_login(request):
    """دخول سريع للتجربة المحلية فقط.

    مقفول إلا لو ALLOW_DEMO_LOGIN متفتح صريح في الإعدادات (settings_dev بيفتحه)،
    ولازم DEBUG كمان. يعني أي نسخة منشورة مش بتنشئ ولا بتدخّل مستخدم تجريبي.
    """
    if not (getattr(settings, "ALLOW_DEMO_LOGIN", False) and settings.DEBUG):
        return redirect("login")
    user, created = User.objects.get_or_create(
        username="demo", defaults={"is_staff": True, "is_superuser": True}
    )
    if created:
        user.set_password("demo12345")
        user.save()
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return redirect(request.GET.get("next") or "dashboard")
