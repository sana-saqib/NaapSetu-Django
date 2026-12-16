"""Shared role gates, form errors and page rendering for the legacy workspace."""

from functools import wraps

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from legacy.models import TailorProfiles

from .overview import badges


class Invalid(Exception):
    def __init__(self, message, field="form"):
        self.field = field
        super().__init__(message)


def require(condition, message, field="form"):
    if not condition:
        raise Invalid(message, field)


def number(value):
    value = str(value)
    return int(value) if value.isascii() and value.isdecimal() and len(value) <= 10 else 0


def owned(query, key):
    row = query.filter(pk=number(key)).first()
    if not row:
        raise Http404
    return row


def workspace(role, section=None):
    def decorate(view):
        @login_required
        @require_http_methods(["GET", "POST"])
        @wraps(view)
        def dispatch(request):
            if request.user.role != role:
                return redirect("dashboard")
            if role == "tailor":
                request.shop = TailorProfiles.objects.filter(user_id=request.user.pk).first()
                if not request.shop and view.__name__ != "profile":
                    return redirect("tailor-profile")
            ctx = {"section": section or view.__name__, "errors": {}, "formValues": request.POST}
            if request.method == "POST":
                try:
                    with transaction.atomic():
                        return view(request, ctx, request.POST)
                except Invalid as error:
                    ctx["errors"][error.field] = str(error)
            response = view(request, ctx, None)
            if response is not None:
                return response
            if role != "admin":
                ctx["badges"] = badges(request.user)
            return render(request, f"accounts/{role}_{view.__name__}.html", ctx)

        return dispatch

    return decorate


def mark_read(user, section, records):
    from django.db import connection
    from django.utils.timezone import now

    from legacy.models import NotificationReads

    ids = set(records)
    if not ids:
        return
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT record_id,event_type,event_id FROM activity_notifications WHERE user_id=%s AND section=%s",
            [user.pk, section],
        )
        receipts = [
            NotificationReads(user_id=user.pk, event_type=t, event_id=i, read_at=now())
            for record, t, i in cursor.fetchall()
            if record in ids
        ]
    NotificationReads.objects.bulk_create(receipts, ignore_conflicts=True)


def end_disabled_sessions(get_response):
    from django.contrib.auth import SESSION_KEY, logout

    def middleware(request):
        if SESSION_KEY in request.session and not request.user.is_authenticated:
            logout(request)
            return redirect("/accounts/login/?account=deactivated")
        return get_response(request)

    return middleware
