from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import HardwareForm, MaterialForm, ProductTemplateForm, ShopSettingsForm
from .models import Hardware, Material, ProductTemplate, ShopSettings


@login_required
def catalog_home(request):
    return render(request, "catalog/catalog_home.html", {
        "materials": Material.objects.all(),
        "hardware": Hardware.objects.all(),
        "templates": ProductTemplate.objects.all(),
    })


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
