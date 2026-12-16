from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path
from django.views.generic import TemplateView

from accounts import (
    administration,
    browse,
    orders,
    passport,
    quotes,
    reviews,
    shop,
    stitching,
)
from accounts.forms import EmailAuthenticationForm
from accounts.views import customer_dashboard, dashboard, register, tailor_dashboard

urlpatterns = [
    path("customer/feedback/", reviews.feedback, name="customer-feedback"),
    path("tailor/alterations/", reviews.alterations, name="tailor-alterations"),
    path("customer/orders/", orders.customer_orders, name="customer-orders"),
    path("tailor/orders/", orders.tailor_orders, name="tailor-orders"),
    path("tailor/measurements/", orders.measurements, name="tailor-measurements"),
    path("reference-image/", stitching.reference_image, name="reference-image"),
    path("customer/request/", stitching.request, name="customer-request"),
    path("customer/requests/", quotes.requests, name="customer-requests"),
    path("tailor/requests/", quotes.incoming, name="tailor-requests"),
    path("customer/tailors/", browse.tailors, name="customer-tailors"),
    path("customer/measurements/", passport.measurements, name="customer-measurements"),
    path("customer/styles/", passport.styles, name="customer-styles"),
    path("customer/permissions/", passport.permissions, name="customer-permissions"),
    path("tailor/profile/", shop.profile, name="tailor-profile"),
    path("tailor/services/", shop.services, name="tailor-services"),
    path("admin/", administration.dashboard),
    path("admin/dashboard/", administration.dashboard, name="admin-dashboard"),
    path("admin/account-access/", administration.access, name="admin-access"),
    path("admin/users/", administration.access),
    path(
        "accounts/login/",
        LoginView.as_view(
            redirect_authenticated_user=True,
            template_name="registration/login.html",
            authentication_form=EmailAuthenticationForm,
        ),
        name="login",
    ),
    path("accounts/register/", register, name="register"),
    path("accounts/logout/", LogoutView.as_view(), name="logout"),
    path("", TemplateView.as_view(template_name="accounts/home.html"), name="home"),
    path("dashboard/", dashboard, name="dashboard"),
    path("customer/dashboard/", customer_dashboard, name="customer-dashboard"),
    path("tailor/dashboard/", tailor_dashboard, name="tailor-dashboard"),
]
