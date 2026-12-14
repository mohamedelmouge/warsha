from django.urls import path

from . import views

urlpatterns = [
    path("", views.invoice_list, name="invoice_list"),
    path("from-project/<int:project_pk>/", views.invoice_from_project, name="invoice_from_project"),
    path("<int:pk>/", views.invoice_detail, name="invoice_detail"),
    path("<int:pk>/edit/", views.invoice_edit, name="invoice_edit"),
    path("<int:pk>/paid/", views.invoice_mark_paid, name="invoice_mark_paid"),
    path("<int:pk>/print/", views.invoice_print, name="invoice_print"),
    path("<int:pk>/lines/add/", views.line_add, name="line_add"),
    path("lines/<int:pk>/delete/", views.line_delete, name="line_delete"),
]
