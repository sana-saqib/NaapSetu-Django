from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from accounts.views import customer_dashboard, tailor_dashboard
from accounts.forms import EmailAuthenticationForm
from accounts.views import dashboard

urlpatterns = [
    path("admin/", admin.site.urls),
    path(
        "accounts/login/",
        LoginView.as_view(
            template_name="registration/login.html",
            authentication_form=EmailAuthenticationForm,
        ),
        name="login",
    ),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("", dashboard, name="dashboard"),
   path("customer/dashboard/", customer_dashboard, name="customer-dashboard"),
path("tailor/dashboard/", tailor_dashboard, name="tailor-dashboard"),
]
