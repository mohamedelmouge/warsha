from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from catalog.models import Material, ProductTemplate

from catalog.models import Offcut

from .calc import calculate_item, q2, spec_from_item
from .drawing import bars_svg, cladding_svg, frame_svg, kitchen_plan_svg, kitchen_svg, sheet_svg
from .forms import CustomerForm, ItemForm, ProjectForm
from .models import Customer, Item, Project
from .plan import plan_project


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


def _item_rows(project, plan=None):
    """أسعار القطع بالهالك الحقيقي من خطة المشروع (خطة واحدة لكل المشروع)."""
    plan = plan if plan is not None else plan_project(project)
    rows = []
    for item in project.items.select_related(
        "frame_material", "glass_material", "panel_material", "worktop_material", "back_material"
    ):
        calc = calculate_item(item, plan)
        rows.append({
            "item": item,
            "calc": calc,
            "price": calc.unit_price,
            "total": calc.unit_price * item.qty,
        })
    return rows


@login_required
def project_detail(request, pk):
    project = get_object_or_404(Project.objects.select_related("customer"), pk=pk)
    plan = plan_project(project)
    rows = _item_rows(project, plan)
    kitchen = [i for i in project.items.all() if i.kind == Item.KIND_KITCHEN]
    total = sum((r["total"] for r in rows), Decimal("0"))
    return render(request, "designs/project_detail.html", {
        "project": project,
        "rows": rows,
        "total": total,
        "plan": plan,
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
    plan = plan_project(item.project)
    spec = spec_from_item(item, plan)
    calc = calculate_item(item, plan)
    if item.kind == Item.KIND_KITCHEN:
        svg = kitchen_svg(spec, item.name)
    elif item.kind == Item.KIND_CLADDING:
        svg = cladding_svg(spec, item.name)
    else:
        svg = frame_svg(spec, calc, item.name)
    return render(request, "designs/item_detail.html", {
        "item": item,
        "spec": spec,
        "calc": calc,
        "svg": svg,
        "total": calc.unit_price * item.qty,
    })


@login_required
def project_cutlist(request, pk):
    project = get_object_or_404(Project, pk=pk)
    plan = plan_project(project)

    panel_groups = []
    for group in plan.panel_groups:
        panel_groups.append({
            "material": group.material,
            "thickness": group.material.thickness_mm,
            "sheet_size": f"{group.material.sheet_width_mm}×{group.material.sheet_height_mm}",
            "sheets": group.sheets,
            "sheet_svgs": [sheet_svg(s) for s in group.sheets],
            "offcut_uses": group.offcut_uses,
            "offcut_m2": round(sum(u.used_area for u in group.offcut_uses) / 1_000_000, 3),
            "too_big": group.too_big,
            "leftovers": [{"width_mm": int(w), "height_mm": int(h)} for w, h in group.leftovers],
            "leftover_m2": group.leftover_m2,
            "used_m2": group.used_m2,
            "bought_m2": group.bought_m2,
            "waste_percent": group.waste_percent,
            "pieces": group.pieces,
        })

    bar_groups = []
    for group in plan.bar_groups:
        bar_groups.append({
            "material": group.material,
            "plan": group.plan,
            "bars": group.plan.bars,
            "too_long": group.plan.too_long,
            "reusable": group.plan.reusable,
            "used_m": round(group.plan.used_mm / 1000, 3),
            "bought_m": round(group.plan.bought_mm / 1000, 3),
            "waste_percent": group.waste_percent,
            "svg": bars_svg(group.plan, group.material.name),
        })

    profile_groups = []
    for group in plan.profile_groups:
        profile_groups.append({
            "name": group.name,
            "system": group.system,
            "plan": group.plan,
            "bars": group.plan.bars,
            "too_long": group.plan.too_long,
            "reusable": group.plan.reusable,
            "used_m": round(group.plan.used_mm / 1000, 3),
            "bought_m": round(group.plan.bought_mm / 1000, 3),
            "waste_percent": group.waste_percent,
            "svg": bars_svg(group.plan, group.name),
        })

    return render(request, "designs/cutlist.html", {
        "project": project,
        "panel_groups": panel_groups,
        "bar_groups": bar_groups,
        "profile_groups": profile_groups,
        "plan": plan,
        "leftovers_total": len(plan.leftovers),
    })


@login_required
def project_purchase_order(request, pk):
    """طلبية المشتريات: الأعواد والإكسسوارات والزجاج اللي الورشة بتشتريها للمشروع."""
    from collections import OrderedDict

    project = get_object_or_404(Project, pk=pk)
    plan = plan_project(project)

    profiles = []
    for group in plan.profile_groups:
        profiles.append({
            "name": group.name,
            "system": group.system.name,
            "bars": len(group.plan.bars),
            "bar_length_mm": group.system.bar_length_mm,
            "metres": round(group.plan.bought_mm / 1000, 2),
            "used_m": round(group.plan.used_mm / 1000, 2),
            "reusable": len(group.plan.reusable),
        })
    bar_materials = []
    for group in plan.bar_groups:
        bar_materials.append({
            "name": group.material.name,
            "bars": len(group.plan.bars),
            "bar_length_mm": group.plan.stock_length_mm,
            "metres": round(group.plan.bought_mm / 1000, 2),
            "reusable": len(group.plan.reusable),
        })

    glass = OrderedDict()
    gaskets = OrderedDict()
    hardware = OrderedDict()
    steel_m = Decimal("0")
    for item in project.items.select_related("system", "glass_material"):
        calc = calculate_item(item, plan)
        for pane in calc.glass:
            key = (pane.width_mm, pane.height_mm, pane.material)
            row = glass.setdefault(key, {"width_mm": pane.width_mm, "height_mm": pane.height_mm,
                                         "material": pane.material, "qty": 0})
            row["qty"] += pane.qty * item.qty
        for line in calc.cost_lines:
            if line.label.startswith("حديد تسليح"):
                steel_m += line.qty
            elif line.label.startswith("جوان"):
                row = gaskets.setdefault(line.label, {"label": line.label, "qty": Decimal("0"), "unit": line.unit})
                row["qty"] += line.qty * item.qty
        for line in calc.hardware:
            row = hardware.setdefault(line.label, {"label": line.label, "qty": Decimal("0"), "unit": line.unit})
            row["qty"] += line.qty * item.qty

    steel_bars = int((steel_m / Decimal("6")).to_integral_value(rounding="ROUND_CEILING")) if steel_m else 0

    return render(request, "designs/purchase_order.html", {
        "project": project,
        "profiles": profiles,
        "bar_materials": bar_materials,
        "steel_m": q2(steel_m),
        "steel_bars": steel_bars,
        "glass": [
            {**row, "area": round(row["width_mm"] * row["height_mm"] * row["qty"] / 1_000_000, 3)}
            for row in glass.values()
        ],
        "gaskets": list(gaskets.values()),
        "hardware": list(hardware.values()),
        "panel_groups": plan.panel_groups,
        "offcuts_used": plan.offcuts_used,
    })


@login_required
def project_leftovers_to_stock(request, pk):
    """يحوّل بواقي الألواح القابلة للاستخدام في المشروع لمخزون بواقي."""
    project = get_object_or_404(Project, pk=pk)
    if request.method != "POST":
        return redirect("project_cutlist", pk=project.pk)
    plan = plan_project(project)
    created = 0
    for leftover in plan.leftovers:
        Offcut.objects.create(
            material=leftover["material"],
            width_mm=leftover["width_mm"],
            height_mm=leftover["height_mm"],
            note=f"بقية من مشروع {project.title[:60]}",
        )
        created += 1
    if created:
        messages.success(request, f"اتضاف {created} بقية للمخزون.")
    else:
        messages.info(request, "مفيش بواقي بحجم يستاهل التخزين في المشروع ده.")
    return redirect("project_cutlist", pk=project.pk)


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

    ولو مقفول، مفيش تحويل صامت: بنشرح للمستخدم إنه شغال بإعدادات الإنتاج وإزاي
    يشغّل إعدادات التطوير.
    """
    flag_on = bool(getattr(settings, "ALLOW_DEMO_LOGIN", False))
    if not (flag_on and settings.DEBUG):
        return render(request, "registration/demo_off.html", {
            "debug_on": settings.DEBUG,
            "flag_on": flag_on,
        }, status=200)

    # أي فشل في الدخول التجريبي بيتشرح في نفس الصفحة، مفيش تحويل صامت.
    from django.db import DatabaseError

    try:
        user, created = User.objects.get_or_create(
            username="demo", defaults={"is_staff": True, "is_superuser": True}
        )
        if created:
            user.set_password("demo12345")
            user.save()
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    except DatabaseError as exc:
        return render(request, "registration/demo_off.html", {
            "debug_on": settings.DEBUG,
            "flag_on": flag_on,
            "problem": "قاعدة البيانات مش متجهزة (الجداول ناقصة). شغّل "
                       "<code>run_dev.bat migrate</code> (أو <code>./run_dev.sh migrate</code>) "
                       "وبعدها ارجع للينك ده.",
            "detail": exc.__class__.__name__,
        }, status=200)
    except Exception as exc:  # noqa: BLE001 - الدخول التجريبي مساعد، نشرح بدل ما نقع
        return render(request, "registration/demo_off.html", {
            "debug_on": settings.DEBUG,
            "flag_on": flag_on,
            "problem": "الدخول التجريبي فشل قبل ما يكمّل.",
            "detail": f"{exc.__class__.__name__}: {exc}",
        }, status=200)

    next_url = request.GET.get("next")
    if next_url and not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        next_url = None
    return redirect(next_url or "dashboard")
