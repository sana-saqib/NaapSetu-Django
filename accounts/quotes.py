import re
from datetime import date
from decimal import Decimal

from django.db.models import F, OuterRef, Q
from django.http import HttpResponseRedirect
from django.utils.timezone import localdate, now

from legacy import models as db

from .browse import at_capacity
from .workspace import mark_read, number, owned, require, workspace


def records():
    return (
        db.OrderRequests.objects.filter(service__tailor_id=F("tailor_id"))
        .annotate(
            shop_name=F("tailor__shop_name"),
            customer_name=F("customer__name"),
            garment_type=F("service__garment_type"),
            request_status=F("status"),
        )
        .order_by("-created_at", "-pk")
    )


def shared(shop, profile_id):
    return db.MeasurementPermissions.objects.filter(
        profile_id=profile_id, tailor=shop, revoked_at=None
    ).exists()


def outfits(record, shop=None):
    items = (
        db.RequestOutfits.objects.filter(
            request=record, measurement_version__profile__customer_id=record.customer_id
        )
        .select_related("style", "measurement_version__profile")
        .order_by("position")
    )
    for item in items:
        v = item.measurement_version
        item.profile_name = v.profile.profile_name
        item.measurement_saved_at = v.created_at
        if item.style and item.style.customer_id == record.customer_id:
            item.style_name = item.style.name
            item.preferences = item.style.preferences
        if shop and shared(shop, v.profile_id):
            item.shared = True
            item.measurements = db.MeasurementValues.objects.filter(version=v).order_by(
                "measurement_name"
            )
    return items


def accept(record, quote, shop):
    require(
        not at_capacity(shop),
        "This tailor is at capacity. You can try accepting the quotation again later.",
    )
    require(
        not db.Orders.objects.filter(quotation__request=record).exists(),
        "An order has already been created for this request.",
    )
    primary = db.RequestOutfits.objects.filter(request=record, position=1).first()
    versions = db.MeasurementVersions.objects.filter(
        profile_id=record.profile_id, profile__customer_id=record.customer_id
    )
    if primary:
        versions = versions.filter(pk=primary.measurement_version_id)
    version = versions.order_by("-version_no").first()
    require(version, "This request has no saved measurement version, so an order cannot be created.")
    snapshot = {}
    if record.style_id:
        style = owned(db.StyleProfiles.objects.filter(customer_id=record.customer_id), record.style_id)
        snapshot = {"name": style.name, "preferences": style.preferences}
    order = db.Orders.objects.create(
        quotation=quote,
        measurement_version=version,
        style_snapshot=snapshot,
        status="confirmed",
        confirmed_at=now(),
    )
    db.OrderStatusHistory.objects.create(order=order, status="confirmed", changed_at=now())


@workspace("customer")
def requests(request, ctx, post):
    rows = records().filter(customer_id=request.user.pk)
    messages = {
        "accepted": "Quotation accepted. Your order has been created.",
        "rejected": "Quotation rejected.",
        "revision_requested": "Revision requested. The tailor can send a revised quotation.",
    }
    if post is not None:
        action = post.get("action")
        require(action in messages, "Choose a valid quotation action.")
        record = owned(rows.select_for_update(), post.get("request_id"))
        shop = owned(db.TailorProfiles.objects.select_for_update(), record.tailor_id)
        quote = db.Quotations.objects.select_for_update().filter(request=record).order_by("-pk").first()
        require(
            record.status == "quoted"
            and quote
            and quote.pk == number(post.get("quotation_id"))
            and quote.status == "sent",
            "This quotation has already been handled.",
        )
        if action == "accepted":
            accept(record, quote, shop)
        elif action == "rejected":
            record.status = "declined"
            record.save(update_fields=["status"])
        else:
            note = post.get("revision_note", "").strip()
            require(len(note) <= 1000, "Keep your revision note to 1,000 characters or fewer.")
            quote.revision_note = note or None
        quote.status = action
        quote.save(update_fields=["status", "revision_note"])
        return HttpResponseRedirect("?updated=" + action)
    rows = rows.prefetch_related("quotations_set")
    for record in rows:
        record.outfits = outfits(record)
        record.quotations = sorted(record.quotations_set.all(), key=lambda q: q.pk)
    mark_read(request.user, "requests", [r.pk for r in rows])
    ctx.update(requests=rows, successMessage=messages.get(request.GET.get("updated")))


def price(raw, field, message, free=False):
    value = raw.strip()
    require(re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,2})?", value), message, field)
    amount = Decimal(value)
    require(amount > 0 or free, message, field)
    return amount


def send_quote(record, post, shop):
    latest = db.Quotations.objects.select_for_update().filter(request=record).order_by("-pk").first()
    require(
        (record.status == "pending" and not latest)
        or (record.status == "quoted" and latest and latest.status == "revision_requested"),
        "Only a new request or a requested revision can receive a quotation.",
    )
    require(
        not at_capacity(shop),
        "Your shop is at capacity. Finish an active order before sending this quotation.",
    )
    lines = []
    items = record.requestoutfits_set.order_by("position")
    pickup = None
    if items:
        pickup = price(
            post.get("pickup_fee", ""),
            "pickup_fee",
            "Enter a pickup fee, or 0 if pickup is free.",
            True,
        )
        amount = pickup
        for item in items:
            value = price(
                post.get(f"outfit_prices[{item.pk}]", ""),
                f"outfit_price_{item.pk}",
                f"Enter a positive stitching price for outfit {item.position}.",
            )
            lines.append({"position": item.position, "price": f"{value:.2f}"})
            amount += value
        require(
            amount <= Decimal("99999999.99"),
            "The quote total cannot exceed PKR 99,999,999.99.",
            "amount",
        )
    else:
        amount = price(
            post.get("amount", ""), "amount", "Enter a positive price up to PKR 99,999,999.99."
        )
    try:
        deadline = date.fromisoformat(post.get("deadline", ""))
    except ValueError:
        deadline = date.min
    require(
        deadline >= localdate() and deadline.isoformat() == post.get("deadline"),
        "Choose a delivery date that is today or later.",
        "deadline",
    )
    db.Quotations.objects.create(
        request=record,
        status="sent",
        amount=amount,
        deadline=deadline,
        outfit_prices=lines or None,
        pickup_fee=pickup,
    )
    record.status = "quoted"
    record.save(update_fields=["status"])


@workspace("tailor", "requests")
def incoming(request, ctx, post):
    shop = request.shop
    rows = records().filter(tailor=shop)
    if post is not None:
        if "dismiss_decline_id" in post:
            quote = owned(
                db.Quotations.objects.filter(
                    request__tailor=shop, status="rejected", request__status="declined"
                ),
                post["dismiss_decline_id"],
            )
            quote.tailor_decline_dismissed_at = now()
            quote.save(update_fields=["tailor_decline_dismissed_at"])
            return HttpResponseRedirect(request.path)
        record = owned(rows.select_for_update(), post.get("request_id"))
        shop = owned(db.TailorProfiles.objects.select_for_update(), shop.pk)
        send_quote(record, post, shop)
        return HttpResponseRedirect("?sent=1")
    latest = db.Quotations.objects.filter(request_id=OuterRef("pk")).order_by("-pk")
    rows = rows.annotate(
        last_status=latest.values("status")[:1],
        quotation_id=latest.values("pk")[:1],
        tailor_decline_dismissed_at=latest.values("tailor_decline_dismissed_at")[:1],
    )
    pending = rows.filter(Q(status="pending") | Q(status="quoted", last_status="revision_requested"))
    key = request.POST.get("request_id") or request.GET.get("request_id")
    if key:
        record = owned(pending, key)
        if request.GET.get("request_id") == str(record.pk):
            mark_read(request.user, "requests", [record.pk])
        items = outfits(record, shop)
        for i in items:
            i.input = request.POST.get(f"outfit_prices[{i.pk}]", "")
            i.error = ctx["errors"].get(f"outfit_price_{i.pk}")
        if record.style_id and record.style.customer_id == record.customer_id:
            record.style_name = record.style.name
            ctx["stylePreferences"] = record.style.preferences
        if shared(shop, record.profile_id) and record.profile.customer_id == record.customer_id:
            record.active_permission_id = True
            v = (
                db.MeasurementVersions.objects.filter(profile=record.profile)
                .order_by("-version_no")
                .first()
            )
            ctx.update(
                sharedMeasurements=True,
                measurementProfile=dict(
                    profile_name=record.profile.profile_name, version_created_at=v and v.created_at
                ),
                measurementValues=db.MeasurementValues.objects.filter(version=v).order_by(
                    "measurement_name"
                ),
            )
        ctx.update(
            selectedRequest=record,
            requestOutfits=items,
            pricingOutfits=items,
            shopAtCapacity=at_capacity(shop),
            fabricDetails=record.fabric_type or record.fabric_color or record.fabric_preferences,
            quoteResponse=record.quotations_set.order_by("-pk").first(),
            today=localdate(),
            values=request.POST,
            pickupInput=request.POST.get("pickup_fee", ""),
        )
    else:
        ctx.update(
            requests=pending,
            closedRequests=rows.filter(status="declined", last_status="rejected").order_by(
                "-quotation_id"
            ),
        )
    if request.GET.get("sent") == "1":
        ctx["successMessage"] = "Quotation sent successfully."
