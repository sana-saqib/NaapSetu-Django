from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render


@login_required
def dashboard(request):
    if request.user.role == "customer":
        return redirect("customer-dashboard")
    if request.user.role == "tailor":
        return redirect("tailor-dashboard")
    return render(request, "accounts/dashboard.html")
@login_required
def customer_dashboard(request):
    return render(request, "accounts/customer_dashboard.html")


@login_required
def tailor_dashboard(request):
    return render(request, "accounts/tailor_dashboard.html")
