from django.contrib import admin

from .models import Customer, Item, ItemHardware, Project


class ItemInline(admin.TabularInline):
    model = Item
    extra = 0


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "address")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "customer", "status", "created_at")
    inlines = [ItemInline]


admin.site.register(ItemHardware)
