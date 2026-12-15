from django.urls import path

from . import views

urlpatterns = [
    path("", views.catalog_home, name="catalog_home"),
    path("materials/new/", views.material_edit, name="material_create"),
    path("materials/<int:pk>/", views.material_edit, name="material_edit"),
    path("hardware/new/", views.hardware_edit, name="hardware_create"),
    path("hardware/<int:pk>/", views.hardware_edit, name="hardware_edit"),
    path("templates/new/", views.template_edit, name="template_create"),
    path("templates/<int:pk>/", views.template_edit, name="template_edit"),
    path("settings/", views.shop_settings, name="shop_settings"),
    path("offcuts/new/", views.offcut_create, name="offcut_create"),
    path("offcuts/<int:pk>/delete/", views.offcut_delete, name="offcut_delete"),
]
