from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from legacy.models import TailorProfiles

from .forms import SignupForm
from .overview import customer_context, shop_feedback, tailor_context


@login_required
def dashboard(request):
    if request.user.role == "customer":
        return redirect("customer-dashboard")
    if request.user.role == "tailor":
        return redirect("tailor-dashboard")
    return redirect("admin-dashboard")


@login_required
def customer_dashboard(request):
    if request.user.role != "customer":
        return redirect("dashboard")
    return render(request, "accounts/customer_overview.html", customer_context(request.user))


@login_required
def tailor_dashboard(request):
    if request.user.role != "tailor":
        return redirect("dashboard")
    profile = TailorProfiles.objects.filter(user_id=request.user.pk).first()
    if not profile:
        return redirect("tailor-profile")
    context = tailor_context(request.user, profile)
    if request.method == "POST":
        key = request.POST.get("dismiss_feedback_id", "")
        if (
            key.isdecimal()
            and len(key) <= 10
            and shop_feedback(profile)
            .filter(pk=int(key), tailor_dismissed_at=None)
            .update(tailor_dismissed_at=timezone.now())
        ):
            return redirect("tailor-dashboard")
        context["dismissError"] = "Feedback could not be dismissed."
    return render(request, "accounts/tailor_overview.html", context)


def register(request):
    if request.method == "GET" and (role := request.session.pop("registered_role", None)):
        return render(request, "registration/register.html", {"created_role": role})
    initial = {"role": "tailor" if request.GET.get("role") == "tailor" else "customer"}
    form = SignupForm(request.POST if request.method == "POST" else None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            with transaction.atomic():
                user = get_user_model()(
                    name=data["name"],
                    email=data["email"],
                    phone=data["phone"] or None,
                    role=data["role"],
                    is_active=True,
                    must_change_password=False,
                    created_at=timezone.now(),
                    sign_in_tracking_started=True,
                )
                user.set_password(data["password"])
                user.save()
        except IntegrityError:
            form.add_error("email", "An account with this email already exists.")
        else:
            request.session["registered_role"] = user.role
            return redirect("register")
    return render(request, "registration/register.html", {"form": form})
