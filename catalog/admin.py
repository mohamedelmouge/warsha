from django.contrib import admin

from .models import Hardware, Material, ProductTemplate, ShopSettings

admin.site.register([Material, Hardware, ProductTemplate, ShopSettings])
