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
    path("upvc/new/", views.upvc_system_edit, name="upvc_system_create"),
    path("upvc/<int:pk>/", views.upvc_system_edit, name="upvc_system_edit"),
    path("cut-rules/new/", views.cut_rule_edit, name="cut_rule_create"),
    path("cut-rules/<int:pk>/", views.cut_rule_edit, name="cut_rule_edit"),
    path("colors/new/", views.color_edit, name="color_create"),
    path("colors/<int:pk>/", views.color_edit, name="color_edit"),
    path("alu/new/", views.alu_system_edit, name="alu_system_create"),
    path("alu/<int:pk>/", views.alu_system_edit, name="alu_system_edit"),
    path("alu-profiles/new/", views.alu_profile_edit, name="alu_profile_create"),
    path("alu-profiles/<int:pk>/", views.alu_profile_edit, name="alu_profile_edit"),
    path("settings/", views.shop_settings, name="shop_settings"),
    path("offcuts/new/", views.offcut_create, name="offcut_create"),
    path("offcuts/<int:pk>/delete/", views.offcut_delete, name="offcut_delete"),
]
