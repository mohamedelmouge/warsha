from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import HardwareForm, MaterialForm, OffcutForm, ProductTemplateForm, ShopSettingsForm
from .models import Hardware, Material, Offcut, ProductTemplate, ShopSettings


@login_required
def catalog_home(request):
    return render(request, "catalog/catalog_home.html", {
        "materials": Material.objects.all(),
        "hardware": Hardware.objects.all(),
        "templates": ProductTemplate.objects.all(),
        "offcuts": Offcut.objects.select_related("material").filter(is_active=True),
        "offcut_form": OffcutForm(),
    })


@login_required
def offcut_create(request):
    form = OffcutForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "اتضافت البقية للمخزون.")
    else:
        messages.error(request, "البقية مش مكتملة.")
    return redirect("catalog_home")


@login_required
def offcut_delete(request, pk):
    offcut = get_object_or_404(Offcut, pk=pk)
    if request.method == "POST":
        offcut.delete()
        messages.success(request, "اتشالت من المخزون.")
    return redirect("catalog_home")


@login_required
def material_edit(request, pk=None):
    instance = get_object_or_404(Material, pk=pk) if pk else None
    form = MaterialForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم الحفظ.")
        return redirect("catalog_home")
    return render(request, "catalog/form.html", {"form": form, "title": "خامة"})


@login_required
def hardware_edit(request, pk=None):
    instance = get_object_or_404(Hardware, pk=pk) if pk else None
    form = HardwareForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم الحفظ.")
        return redirect("catalog_home")
    return render(request, "catalog/form.html", {"form": form, "title": "إكسسوار"})


@login_required
def template_edit(request, pk=None):
    instance = get_object_or_404(ProductTemplate, pk=pk) if pk else None
    form = ProductTemplateForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم الحفظ.")
        return redirect("catalog_home")
    return render(request, "catalog/form.html", {"form": form, "title": "قالب منتج"})


@login_required
def shop_settings(request):
    instance = ShopSettings.get()
    form = ShopSettingsForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم حفظ الإعدادات.")
        return redirect("shop_settings")
    return render(request, "catalog/form.html", {"form": form, "title": "إعدادات الورشة"})
