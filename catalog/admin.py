from django.contrib import admin

from .models import Hardware, Material, Offcut, ProductTemplate, ShopSettings

admin.site.register([Material, Hardware, ProductTemplate, ShopSettings, Offcut])
