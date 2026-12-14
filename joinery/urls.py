from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from designs import views as design_views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("demo/", design_views.demo_login, name="demo_login"),
    path("", include("designs.urls")),
    path("billing/", include("billing.urls")),
    path("catalog/", include("catalog.urls")),
]
