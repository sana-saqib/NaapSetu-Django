import re
from datetime import datetime
from decimal import Decimal

from django.db.models import F
from django.http import Http404, HttpResponseRedirect
from django.utils import timezone

from legacy import models as db

from .overview import order_rows
from .quotes import outfits, shared
from .workspace import mark_read, number, owned, require, workspace

NEXT = {
    "confirmed": "cutting",
    "cutting": "stitching",
    "stitching": "ready",
    "ready": "delivered",
    "delivered": None,
}
MESSAGES = {
    "fabric": "Fabric details saved.",
    "dispatch": "Pickup dispatched.",
    "status": "Order status updated.",
    "unchanged": "The order was already at that status. No change was made.",
    "alteration": "Alteration request sent to your tailor.",
}


def scoped(request):
    rows = order_rows().filter(
        measurement_version__profile__customer_id=F("quotation__request__customer_id")
    )
    if request.user.role == "customer":
        return rows.filter(quotation__request__customer_id=request.user.pk)
    return rows.filter(quotation__request__tailor=request.shop)


@workspace("tailor", "orders")
def measurements(request, ctx, post):
    if post is not None:
        raise Http404
    order = None
    if "order_id" in request.GET:
        order = owned(scoped(request), request.GET["order_id"])
        record = order.quotation.request
        version = order.measurement_version
        if "outfit_id" in request.GET:
            version = owned(
                record.requestoutfits_set.all(), request.GET["outfit_id"]
            ).measurement_version
        if version.profile.customer_id != record.customer_id:
            raise Http404
        profile = version.profile
    else:
        profile = owned(db.MeasurementProfiles.objects.all(), request.GET.get("profile_id"))
        version = profile.measurementversions_set.order_by("-version_no").first()
    if not shared(request.shop, profile.pk):
        raise Http404
    ctx.update(
        orderContext=bool(order),
        profileName=profile.profile_name,
        gender=profile.gender,
        row=order,
        versionNo=version and version.version_no,
        versionDate=version and version.created_at,
        backHref=f"/tailor/orders/?order_id={order.pk}" if order else "/tailor/requests/",
        backLabel="Back to order" if order else "Back to requests",
        measurements=db.MeasurementValues.objects.filter(version=version)
        .values("value_cm", name=F("measurement_name"))
        .order_by("name"),
    )


def update(order, post):
    record = order.quotation.request
    pickup = record.pickup_address is not None
    action = post.get("action")
    if action == "dispatch_pickup":
        require(
            pickup and order.status == "confirmed" and not order.pickup_dispatched_at,
            "Pickup cannot be dispatched at this stage.",
        )
        order.pickup_dispatched_at = timezone.now()
        order.save(update_fields=["pickup_dispatched_at"])
        return "dispatch"
    if action == "save_fabric":
        require(
            not db.FabricRecords.objects.filter(order=order).exists(),
            "Fabric details have already been recorded for this order.",
        )
        quantity = None
        received = timezone.now()
        source = "customer"
        if pickup:
            require(
                order.pickup_dispatched_at and order.status == "confirmed",
                "Dispatch pickup before confirming fabric received.",
            )
        else:
            source = post.get("source", "tailor")
            require(source in ("tailor", "customer"), "Choose who supplied the fabric.")
            require(
                record.stitching_details is None or source == "tailor",
                "Fabric for new requests must be arranged by the tailor.",
            )
            quantity = post.get("quantity", "").strip()
            require(
                re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,2})?", quantity) and Decimal(quantity) > 0,
                "Enter a quantity greater than 0 and no more than 999.99 metres.",
                "quantity",
            )
            if post.get("received_at"):
                try:
                    received = timezone.make_aware(
                        datetime.strptime(post["received_at"], "%Y-%m-%dT%H:%M")
                    )
                except ValueError:
                    require(
                        False,
                        "Enter a valid fabric receipt date and time, or leave it blank.",
                        "received_at",
                    )
        db.FabricRecords.objects.create(
            order=order, source=source, quantity=quantity, received_at=received
        )
        return "fabric"
    require(action == "update_status", "Choose a valid order action.")
    status = post.get("status")
    require(status in NEXT, "Choose a valid order status.", "status")
    if status == order.status:
        return "unchanged"
    require(status == NEXT[order.status], "Move the order forward by one step at a time.")
    if status == "cutting" and (pickup or record.stitching_details is not None):
        require(
            db.FabricRecords.objects.filter(
                order=order, source="customer" if pickup else "tailor", received_at__isnull=False
            ).exists(),
            "Arrange and record fabric before cutting.",
        )
    order.status = status
    order.save(update_fields=["status"])
    db.OrderStatusHistory.objects.create(order=order, status=status, changed_at=timezone.now())
    return "status"


def orders(request, ctx, post):
    tailor = request.user.role == "tailor"
    rows = scoped(request)
    key = request.POST.get("order_id") or request.GET.get("order_id")
    if post is not None:
        order = owned(rows.select_for_update(), post.get("order_id"))
        if tailor:
            saved = update(order, post)
        else:
            require(
                post.get("action") == "create_alteration"
                and order.status in ("confirmed", "cutting", "stitching"),
                "Alteration requests can only be submitted while your garment is in progress (Confirmed, Cutting, or Stitching) before it is marked Ready.",
            )
            issue = post.get("issue", "").strip()
            require(
                5 <= len(issue) <= 2000, "Describe the adjustment in 5 to 2,000 characters.", "issue"
            )
            db.AlterationRequests.objects.create(order=order, issue=issue, status="open")
            saved = "alteration"
        return HttpResponseRedirect(f"?order_id={order.pk}&saved={saved}")
    rows = list(
        rows.annotate(
            shop_name=F("quotation__request__tailor__shop_name"),
            deadline=F("quotation__deadline"),
            fabric_id=F("fabricrecords__pk"),
            fit_rating=F("fitfeedback__rating"),
            fit_notes=F("fitfeedback__notes"),
        ).order_by("-confirmed_at", "-pk")
    )
    if tailor:
        if key and not any(o.pk == number(key) for o in rows):
            raise Http404
        views = {"all": "All orders", "in_progress": "In progress", "completed": "Completed"}
        view = request.GET.get("view", "all")
        status = request.GET.get("status", "all")
        if view not in views:
            view = "all"
        if status not in NEXT:
            status = "all"
        completed = sum(o.status == "delivered" for o in rows)
        ctx.update(
            views=views,
            view=view,
            statusFilter=status,
            viewCounts={"all": len(rows), "completed": completed, "in_progress": len(rows) - completed},
        )
        rows = [
            o
            for o in rows
            if (status == "all" or o.status == status)
            and (view == "all" or (view == "completed") == (o.status == "delivered"))
        ]
    order = next((o for o in rows if o.pk == number(key)), rows[0] if rows else None)
    ctx.update(
        orders=rows,
        selectedOrder=order,
        tailor=tailor,
        statusNames={
            "confirmed": "Confirmed",
            "fabric_arranged": "Fabric pickup"
            if order and order.quotation.request.pickup_address
            else "Fabric arranged",
            **{s: s.title() for s in NEXT if s != "confirmed"},
        },
        successMessage=MESSAGES.get(request.GET.get("saved")),
        today=timezone.localdate(),
    )
    if not order:
        return
    if not tailor or number(request.GET.get("order_id")) == order.pk:
        mark_read(request.user, "orders", [order.pk])
    quote = order.quotation
    record = quote.request
    for field in (
        "request_id",
        "pickup_address",
        "pickup_phone",
        "stitching_details",
        "fabric_type",
        "fabric_color",
        "fabric_preferences",
        "reference_image_path",
    ):
        setattr(order, field, getattr(record, field))
    pickup = record.pickup_address is not None
    fabric = getattr(order, "fabricrecords", None)
    received = fabric and fabric.received_at
    order.fabric_received_at = received
    order.fabric_source = fabric.source if fabric else record.fabric_source
    order.fabric_quantity = fabric and fabric.quantity
    order.quoted_amount = quote.amount
    order.quotation_deadline = quote.deadline
    order.profile_name = order.measurement_version.profile.profile_name
    order.measurement_saved_at = order.measurement_version.created_at
    order.has_measurement_permission = tailor and shared(
        request.shop, order.measurement_version.profile_id
    )
    items = outfits(record, request.shop if tailor else None)
    prices = {line["position"]: line["price"] for line in quote.outfit_prices or []}
    for item in items:
        item.price = prices.get(item.position)
    history = list(
        db.OrderStatusHistory.objects.filter(order=order).order_by("pk").values("status", "changed_at")
    )
    dates = {e["status"]: e["changed_at"] for e in history}
    if received:
        history.append(
            dict(
                status="fabric_received" if pickup and not tailor else "fabric_arranged",
                changed_at=received,
            )
        )
    if order.pickup_dispatched_at and not tailor:
        history.append(dict(status="fabric_pickup_dispatched", changed_at=order.pickup_dispatched_at))
    history.sort(key=lambda e: e["changed_at"], reverse=True)
    labels = [
        "Confirmed",
        "Fabric pickup" if pickup else "Fabric arranged",
        "Cutting",
        "Stitching",
        "Ready",
        "Delivered",
    ]
    index = {
        "confirmed": int(bool(pickup or received)),
        "cutting": 2,
        "stitching": 3,
        "ready": 4,
        "delivered": 5,
    }[order.status]
    times = [order.confirmed_at, received or order.pickup_dispatched_at] + [
        dates.get(s) for s in list(NEXT)[1:]
    ]
    stages = [
        (
            label,
            bool(received) and (not tailor or i < index) if i == 1 else i < index,
            i == index,
            times[i],
        )
        for i, label in enumerate(labels)
    ]
    if received:
        title, following = (
            "Fabric received",
            "Your tailor has the fabric and can start cutting. No action needed.",
        )
    elif order.pickup_dispatched_at:
        title, following = (
            "Pickup person on the way",
            "Keep your fabric ready at the pickup address. Your tailor will confirm when it reaches the shop.",
        )
    else:
        title, following = (
            "Waiting for fabric pickup",
            "Your tailor will arrange collection. Keep the fabric ready at the pickup address.",
        )
    ctx.update(
        orderOutfits=items,
        pickup_fee=quote.pickup_fee,
        displayTimeline=history,
        orderTimeline=history,
        historyByStatus=dates,
        stages=stages,
        styleSnapshot=order.style_snapshot,
        stylePreferences=(order.style_snapshot or {}).get("preferences", {}),
        orderAlterations=db.AlterationRequests.objects.filter(order=order).order_by("pk"),
        alterationIssue=request.POST.get("issue", ""),
        canRequestAlteration=order.status in ("confirmed", "cutting", "stitching"),
        pickupTitle=title,
        pickupNext=following,
        fabricFormSource=request.POST.get("source", record.fabric_source),
        fabricSource=order.fabric_source,
        nextStatus=None if pickup and not received else NEXT[order.status],
    )


customer_orders = workspace("customer")(orders)
tailor_orders = workspace("tailor")(orders)
