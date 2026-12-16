from django.db.models import F
from django.http import HttpResponseRedirect

from legacy import models as db

from .orders import scoped
from .workspace import mark_read, number, owned, require, workspace


@workspace("customer")
def feedback(request, ctx, post):
    rows = scoped(request).filter(status="delivered")
    if post is not None:
        order = owned(rows.select_for_update(), post.get("order_id"))
        require(post.get("action") == "save_feedback", "Choose a valid action.")
        rating = number(post.get("rating"))
        notes = post.get("notes", "").strip()
        require(1 <= rating <= 5, "Choose a whole-number rating from 1 to 5.", "rating")
        require(len(notes) <= 5000, "Notes must be 5,000 characters or fewer.", "notes")
        require(
            not db.FitFeedback.objects.filter(order=order).exists(),
            "Fit feedback has already been submitted for this order.",
        )
        db.FitFeedback.objects.create(order=order, rating=rating, notes=notes or None)
        return HttpResponseRedirect("?saved=feedback")
    rows = rows.annotate(
        shop_name=F("quotation__request__tailor__shop_name"),
        feedback_id=F("fitfeedback__pk"),
        rating=F("fitfeedback__rating"),
        notes=F("fitfeedback__notes"),
    ).order_by("-confirmed_at", "-pk")
    key = request.POST.get("order_id") or request.GET.get("order_id")
    if key:
        rows = [owned(rows, key)]
    mark_read(request.user, "feedback", [o.pk for o in rows if not o.feedback_id])
    ctx.update(
        orders=rows,
        stars=range(1, 6),
        formValues=dict(rating=number(request.POST.get("rating")), notes=request.POST.get("notes", "")),
    )
    if request.GET.get("saved") == "feedback":
        ctx["successMessage"] = "Fit feedback saved. Your tailor can now view your rating and notes."


@workspace("tailor")
def alterations(request, ctx, post):
    rows = (
        db.AlterationRequests.objects.filter(order__in=scoped(request))
        .annotate(
            customer_name=F("order__quotation__request__customer__name"),
            garment_type=F("order__quotation__request__service__garment_type"),
        )
        .order_by("-pk")
    )
    if post is not None:
        alteration = owned(rows.select_for_update(), post.get("alteration_id"))
        status = post.get("status")
        if status == alteration.status:
            return HttpResponseRedirect("?saved=unchanged")
        require(
            status and status == {"open": "in_progress", "in_progress": "done"}.get(alteration.status),
            "Move the alteration forward by one step at a time.",
            "status",
        )
        alteration.status = status
        alteration.save(update_fields=["status"])
        return HttpResponseRedirect("?saved=status")
    key = request.POST.get("alteration_id") or request.GET.get("alteration_id")
    if key:
        rows = [owned(rows, key)]
        if request.GET.get("alteration_id") == key:
            mark_read(request.user, "alterations", [rows[0].pk])
    ctx.update(
        alterations=rows,
        selectedAlterationId=number(key) or None,
        successMessage={
            "status": "Alteration status updated.",
            "unchanged": "The alteration was already at that status. No change was made.",
        }.get(request.GET.get("saved")),
    )
