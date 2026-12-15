from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("customers/", views.customer_list, name="customer_list"),
    path("customers/new/", views.customer_edit, name="customer_create"),
    path("customers/<int:pk>/", views.customer_detail, name="customer_detail"),
    path("customers/<int:pk>/edit/", views.customer_edit, name="customer_edit"),
    path("projects/", views.project_list, name="project_list"),
    path("projects/new/", views.project_edit, name="project_create"),
    path("projects/<int:pk>/", views.project_detail, name="project_detail"),
    path("projects/<int:pk>/edit/", views.project_edit, name="project_edit"),
    path("projects/<int:pk>/cutlist/", views.project_cutlist, name="project_cutlist"),
    path("projects/<int:pk>/cutlist/leftovers/", views.project_leftovers_to_stock, name="project_leftovers_to_stock"),
    path("projects/<int:pk>/purchase-order/", views.project_purchase_order, name="project_purchase_order"),
    path("projects/<int:project_pk>/items/new/", views.item_edit, name="item_create"),
    path("items/<int:pk>/", views.item_detail, name="item_detail"),
    path("items/<int:pk>/edit/", views.item_edit, name="item_edit_item"),
    path("items/<int:pk>/delete/", views.item_delete, name="item_delete"),
]
