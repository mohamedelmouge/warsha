from django.contrib import admin

from .models import Hardware, Material, Offcut, ProductTemplate, Profile, ProfileSystem, ShopSettings


class ProfileInline(admin.TabularInline):
    model = Profile
    extra = 0


@admin.register(ProfileSystem)
class ProfileSystemAdmin(admin.ModelAdmin):
    list_display = ("name", "depth_mm", "bar_length_mm", "weld_mm", "steel_required", "is_active")
    list_filter = ("is_active", "depth_mm")
    inlines = [ProfileInline]


admin.site.register([Material, Hardware, ProductTemplate, ShopSettings, Offcut, Profile])
