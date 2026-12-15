from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import (AluProfileForm, AluSystemForm, ColorForm, CutRuleForm, HardwareForm, MaterialForm,
                    OffcutForm, ProductTemplateForm, ShopSettingsForm, UpvcSystemForm)
from .models import (AluProfile, AluSystem, Color, CutRule, Hardware, Material, Offcut,
                     ProductTemplate, ProfileSystem, ShopSettings)


def _rule_rows(system):
    """صفوف التخصيمة لكل نوع منتج: الموجود واللي لسه محتاج تسجيل."""
    rules = {rule.product_type: rule for rule in system.cut_rules.all()}
    return [
        {"code": code, "label": label, "rule": rules.get(code)}
        for code, label in CutRule.PRODUCT_TYPE_CHOICES
    ]


@login_required
def catalog_home(request):
    upvc_systems = [
        {"system": system, "rules": _rule_rows(system)}
        for system in ProfileSystem.objects.prefetch_related("cut_rules").filter(is_active=True)
    ]
    alu_systems = [
        {"system": system, "rules": _rule_rows(system)}
        for system in AluSystem.objects.prefetch_related("cut_rules", "profiles").filter(is_active=True)
    ]
    return render(request, "catalog/catalog_home.html", {
        "materials": Material.objects.all(),
        "hardware": Hardware.objects.all(),
        "templates": ProductTemplate.objects.all(),
        "offcuts": Offcut.objects.select_related("material").filter(is_active=True),
        "offcut_form": OffcutForm(),
        "alu_systems": alu_systems,
        "upvc_systems": upvc_systems,
        "colors": Color.objects.all(),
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


@login_required
def alu_system_edit(request, pk=None):
    instance = get_object_or_404(AluSystem, pk=pk) if pk else None
    form = AluSystemForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم حفظ نظام الألوميتال.")
        return redirect("catalog_home")
    return render(request, "catalog/form.html", {"form": form, "title": "نظام ألوميتال"})


@login_required
def alu_profile_edit(request, pk=None):
    instance = get_object_or_404(AluProfile, pk=pk) if pk else None
    initial = {}
    system_id = request.GET.get("system")
    if system_id and not instance:
        initial["system"] = system_id
    form = AluProfileForm(request.POST or None, instance=instance, initial=initial)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم حفظ القطاع.")
        return redirect("catalog_home")
    return render(request, "catalog/form.html", {"form": form, "title": "قطاع ألوميتال"})


@login_required
def upvc_system_edit(request, pk=None):
    instance = get_object_or_404(ProfileSystem, pk=pk) if pk else None
    form = UpvcSystemForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم حفظ نظام UPVC.")
        return redirect("catalog_home")
    return render(request, "catalog/form.html", {"form": form, "title": "نظام UPVC"})


@login_required
def cut_rule_edit(request, pk=None):
    """تعديل صف تخصيمة: أرقام نظام واحد لنوع منتج واحد."""
    instance = get_object_or_404(CutRule, pk=pk) if pk else None
    if instance is None:
        family = request.GET.get("family", CutRule.FAMILY_UPVC)
        system_id = request.GET.get("system")
        product_type = request.GET.get("product_type")
        instance = CutRule(family=family, product_type=product_type or CutRule.PT_FIXED)
        if family == CutRule.FAMILY_ALU:
            instance.alu_system = get_object_or_404(AluSystem, pk=system_id)
        else:
            instance.upvc_system = get_object_or_404(ProfileSystem, pk=system_id)
    form = CutRuleForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        rule = form.save(commit=False)
        rule.family = CutRule.FAMILY_ALU if rule.alu_system_id else CutRule.FAMILY_UPVC
        rule.save()
        messages.success(request, "تم حفظ التخصيمة.")
        return redirect("catalog_home")
    return render(request, "catalog/form.html", {
        "form": form,
        "title": f"تخصيمة — {instance.system} / {instance.get_product_type_display()}",
        "help": "كل رقم هنا داخل الحساب: القص والزجاج والبيد والإكسسوار. غيّر الرقم وشوف السعر يتغيّر على طول.",
    })


@login_required
def color_edit(request, pk=None):
    instance = get_object_or_404(Color, pk=pk) if pk else None
    form = ColorForm(request.POST or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم حفظ اللون.")
        return redirect("catalog_home")
    return render(request, "catalog/form.html", {
        "form": form,
        "title": "لون",
        "help": "فرق السعر نسبة على تكلفة القطاعات أو الألواح. الأبيض = صفر.",
    })
