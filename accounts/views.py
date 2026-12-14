from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from legacy.models import TailorProfiles, TailorServices
from .forms import TailorProfileForm, TailorServiceForm


@login_required
def dashboard(request):
    if request.user.role == "customer":
        return redirect("customer-dashboard")
    if request.user.role == "tailor":
        return redirect("tailor-dashboard")
    return render(request, "accounts/dashboard.html")


@login_required
def customer_dashboard(request):
    if request.user.role != "customer":
        return redirect("dashboard")
    return render(request, "accounts/customer_dashboard.html")


@login_required
def tailor_dashboard(request):
    if request.user.role != "tailor":
        return redirect("dashboard")

    profile = TailorProfiles.objects.filter(
        user_id=request.user.user_id
    ).first()

    if request.method == "POST" and request.POST.get("form_type") == "profile":
        profile_form = TailorProfileForm(request.POST, instance=profile)
        service_form = TailorServiceForm()

        if profile_form.is_valid():
            profile = profile_form.save(commit=False)
            profile.user_id = request.user.user_id
            profile.save()
            return redirect("tailor-dashboard")

    elif request.method == "POST" and request.POST.get("form_type") == "service":
        profile_form = TailorProfileForm(instance=profile)
        service_form = TailorServiceForm(request.POST)

        if profile and service_form.is_valid():
            service = service_form.save(commit=False)
            service.tailor = profile
            service.save()
            return redirect("tailor-dashboard")
    else:
        profile_form = TailorProfileForm(instance=profile)
        service_form = TailorServiceForm()

    services = (
        TailorServices.objects.filter(tailor_id=profile.tailor_id).order_by("service_id")
        if profile
        else []
    )

    return render(
        request,
        "accounts/tailor_dashboard.html",
        {
            "profile": profile,
            "profile_form": profile_form,
            "service_form": service_form,
            "services": services,
        },
    )
