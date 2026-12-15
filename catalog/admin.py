from django.contrib import admin

from .models import (AluProfile, AluSystem, Color, CutRule, Hardware, Material, Offcut, ProductTemplate,
                     Profile, ProfileSystem, ShopSettings)


class ProfileInline(admin.TabularInline):
    model = Profile
    extra = 0


class CutRuleInline(admin.TabularInline):
    model = CutRule
    fk_name = "upvc_system"
    extra = 0


class AluCutRuleInline(admin.TabularInline):
    model = CutRule
    fk_name = "alu_system"
    extra = 0


@admin.register(ProfileSystem)
class ProfileSystemAdmin(admin.ModelAdmin):
    list_display = ("name", "depth_mm", "bar_length_mm", "steel_required", "is_active")
    list_filter = ("is_active", "depth_mm")
    inlines = [ProfileInline, CutRuleInline]


@admin.register(AluSystem)
class AluSystemAdmin(admin.ModelAdmin):
    list_display = ("name", "depth_mm", "bar_length_mm", "price_basis", "is_active")
    inlines = [AluCutRuleInline]


admin.site.register([Material, Hardware, ProductTemplate, ShopSettings, Offcut, Profile, AluProfile, Color, CutRule])
