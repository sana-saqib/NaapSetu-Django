from django.db.models import F, Max, OuterRef, Q
from django.http import HttpResponseNotAllowed, HttpResponseRedirect
from django.utils import timezone

from legacy import models as db

from .templatetags.shop import timestamp
from .workspace import owned, require, workspace

NAVIGATION = (
    ("overview", "Overview", "/admin/dashboard/", "⌂"),
    ("customers", "Customers", "/admin/dashboard/?view=customers", "♙"),
    ("tailors", "Tailors", "/admin/dashboard/?view=tailors", "♧"),
    ("access", "Manage account access", "/admin/account-access/", "⚿"),
    ("services", "Services", "/admin/dashboard/?view=services", "✂"),
)


def accounts():
    return db.Users.objects.filter(role__in=["customer", "tailor"])


@workspace("admin")
def dashboard(request, ctx, post):
    if post is not None:
        return HttpResponseNotAllowed(["GET"])
    view = request.GET.get("view")
    if view == "users":
        view = "customers"
    titles = {
        "overview": "Admin Overview",
        "customers": "Customers",
        "tailors": "Tailors",
        "services": "Services",
    }
    if view not in titles:
        view = "overview"
    status = request.GET.get("status")
    if status not in ("inactive", "active"):
        status = "all"
    role = request.GET.get("role")
    if role not in ("customer", "tailor"):
        role = "all"
    search = request.GET.get("q", "").strip()[:150]
    users = accounts()
    services = db.TailorServices.objects.filter(is_enabled=1, specialization__isnull=False)
    ctx.update(
        title=titles[view],
        section=view,
        view=view,
        navigation=NAVIGATION,
        statusFilter=status,
        roleFilter=role,
        search=search,
        counts=dict(total_users=users.count(), total_tailors=users.filter(role="tailor").count()),
        serviceCount=services.count(),
    )
    if status != "all":
        users = users.filter(is_active=int(status == "active"))
    query = Q(name__icontains=search) | Q(email__icontains=search)
    if view == "services":
        rows = (
            services.annotate(
                shop_name=F("tailor__shop_name"),
                city=F("tailor__city"),
                tailor_name=F("tailor__user__name"),
                is_active=F("tailor__user__is_active"),
            )
            .filter(
                Q(shop_name__icontains=search)
                | Q(city__icontains=search)
                | Q(tailor_name__icontains=search)
                | Q(garment_type__icontains=search)
            )
            .order_by("shop_name", "garment_type", "pk")
        )
    elif view == "tailors":
        rows = (
            users.filter(role="tailor")
            .annotate(shop_name=F("tailorprofiles__shop_name"), city=F("tailorprofiles__city"))
            .filter(query | Q(shop_name__icontains=search))
            .order_by("name", "pk")
        )
        labels = {}
        for uid, label in services.values_list("tailor__user_id", "garment_type"):
            labels.setdefault(uid, set()).add(label)
        for row in rows:
            row.specializations = " & ".join(sorted(labels.get(row.pk, [])))
    else:
        rows = users.filter(query).order_by("-created_at", "-pk")
        if view == "customers":
            rows = rows.filter(role="customer")
        else:
            if role != "all":
                rows = rows.filter(role=role)
            rows = rows[:8]
    ctx["rows"] = rows


@workspace("admin")
def access(request, ctx, post):
    key = request.POST.get("user_id") or request.GET.get("user_id")
    reason = request.POST.get("reason", "").strip()
    if post is not None:
        account = owned(accounts().select_for_update(), post.get("user_id"))
        action = post.get("action")
        require(action in ("activate", "deactivate"), "Choose a valid account action.")
        require(0 < len(reason) <= 1000, "Enter a reason of up to 1,000 characters.")
        active = int(action == "activate")
        if account.is_active == active:
            saved = "unchanged"
        elif post.get("expected_status") != str(account.is_active):
            saved = "review"
        else:
            account.is_active = active
            account.save(update_fields=["is_active"])
            db.AccountAccessHistory.objects.create(
                user=account,
                admin_id=request.user.pk,
                is_active=active,
                reason=reason,
                changed_at=timezone.now(),
            )
            saved = action + "d"
        return HttpResponseRedirect(f"/admin/account-access/?user_id={account.pk}&saved={saved}")
    ctx.update(
        navigation=NAVIGATION,
        reason=reason,
        account=None,
        successMessage={
            "activated": "Account activated.",
            "deactivated": "Account deactivated. Their existing sessions will be ended on their next request.",
            "review": "Account status changed. Review it again before continuing.",
            "unchanged": "The account already has that access status.",
        }.get(request.GET.get("saved")),
    )
    if not key:
        ctx["accounts"] = accounts().order_by("name", "pk")
        return
    account = owned(accounts(), key)
    tailor = account.role == "tailor"
    records = (
        db.OrderRequests.objects.filter(tailor__user_id=account.pk)
        if tailor
        else db.OrderRequests.objects.filter(customer=account)
    )
    orders = db.Orders.objects.filter(quotation__request__in=records)
    latest = (
        db.Quotations.objects.filter(request_id=OuterRef("pk")).order_by("-pk").values("status")[:1]
    )
    pending = records.annotate(last_status=latest).filter(
        Q(status="pending") | Q(status="quoted", last_status__in=["sent", "revision_requested"])
    )
    pending = (
        pending.exclude(pk__in=orders.values("quotation__request_id"))
        .order_by("pk")
        .values_list("pk", flat=True)
    )
    active = orders.exclude(status="delivered").order_by("pk").values_list("pk", flat=True)
    if tailor:
        dates = orders.aggregate(
            Max("confirmed_at"),
            Max("pickup_dispatched_at"),
            Max("fabricrecords__received_at"),
            Max("orderstatushistory__changed_at"),
        )
        ctx["lastOrderActivity"] = max(filter(None, dates.values()), default=None)
    label = "Never signed in" if account.sign_in_tracking_started else "No sign-in recorded"
    if account.last_signed_in_at:
        login = timezone.localtime(account.last_signed_in_at)
        label = timestamp(login)
        ctx["days"] = (timezone.localdate() - login.date()).days
    ctx.update(
        account=account,
        openOrders=active,
        openRequests=pending,
        hasOpen=bool(active or pending),
        signInLabel=label,
        history=db.AccountAccessHistory.objects.filter(user=account)
        .annotate(admin_name=F("admin__name"))
        .order_by("-pk"),
    )
