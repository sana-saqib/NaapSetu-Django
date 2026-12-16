from django.db import connection
from django.db.models import F, OuterRef
from django.utils import timezone

from legacy.models import FitFeedback, OrderRequests, Orders, Quotations


def badges(user):
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT n.section, COUNT(DISTINCT n.record_id)
            FROM activity_notifications n LEFT JOIN notification_reads r
              ON r.user_id=n.user_id AND r.event_type=n.event_type AND r.event_id=n.event_id
            WHERE n.user_id=%s AND r.user_id IS NULL GROUP BY n.section
        """,
            [user.pk],
        )
        return dict(cursor.fetchall())


def progress(order):
    pickup = order["pickup"] is not None
    received = order["received"] is not None
    position = {"cutting": 2, "stitching": 3, "ready": 4}.get(order["status"], int(pickup or received))
    order["line"] = {
        "ready": "Ready for handover",
        "cutting": "Cutting in progress",
        "stitching": "Stitching in progress",
    }.get(
        order["status"],
        "Fabric received · Awaiting cutting"
        if received
        else "Pickup person on the way"
        if pickup and order["pickup_dispatched_at"]
        else "Waiting for fabric pickup"
        if pickup
        else "Order confirmed",
    )
    order["steps"] = []
    for index, label in enumerate(
        [
            "Confirmed",
            "Fabric pickup" if pickup else "Fabric arranged",
            "Cutting",
            "Stitching",
            "Ready",
            "Delivered",
        ]
    ):
        done = index < position
        if index == 1:
            done = received and (pickup or done)
        state = "is-done" if done else "is-current" if index == position else ""
        order["steps"].append((label, state))


def order_rows():
    return Orders.objects.filter(
        quotation__request__service__tailor_id=F("quotation__request__tailor_id")
    ).annotate(
        garment_type=F("quotation__request__service__garment_type"),
        customer_name=F("quotation__request__customer__name"),
    )


def customer_context(user):
    requests = OrderRequests.objects.filter(customer_id=user.pk)
    latest = Quotations.objects.filter(request_id=OuterRef("pk")).order_by("-pk").values("status")[:1]
    orders = (
        order_rows()
        .filter(quotation__request__customer_id=user.pk)
        .order_by("-confirmed_at", "-pk")
        .values(
            "order_id",
            "status",
            "pickup_dispatched_at",
            "garment_type",
            shop_name=F("quotation__request__tailor__shop_name"),
            pickup=F("quotation__request__pickup_address"),
            received=F("fabricrecords__received_at"),
        )
    )
    active = orders.exclude(status="delivered")
    delivered = orders.filter(status="delivered")
    recent = list(active[:3])
    for order in recent:
        progress(order)
    return {
        "badges": badges(user),
        "requestCount": requests.count(),
        "quotationCount": requests.annotate(latest=latest)
        .filter(status="quoted", latest="sent")
        .count(),
        "activeCount": active.count(),
        "completedCount": delivered.count(),
        "orders": recent,
        "deliveredOrder": delivered.filter(fitfeedback__isnull=True).first(),
        "readyOrders": active.filter(status="ready"),
        "dispatchedPickups": active.filter(
            status="confirmed",
            pickup__isnull=False,
            pickup_dispatched_at__isnull=False,
            received__isnull=True,
        )
        .order_by("-pickup_dispatched_at", "-pk")
        .values_list("pk", flat=True),
    }


def shop_feedback(profile):
    return FitFeedback.objects.filter(
        order__quotation__request__tailor=profile, order__quotation__request__service__tailor=profile
    )


def tailor_context(user, profile):
    active = order_rows().filter(
        quotation__request__tailor=profile, status__in=["confirmed", "cutting", "stitching", "ready"]
    )
    overdue = list(
        active.filter(quotation__deadline__lt=timezone.localdate())
        .order_by("quotation__deadline", "confirmed_at", "pk")
        .values(
            "order_id", "status", "customer_name", "garment_type", deadline=F("quotation__deadline")
        )
    )
    feedback = list(
        shop_feedback(profile)
        .annotate(
            customer_name=F("order__quotation__request__customer__name"),
            garment_type=F("order__quotation__request__service__garment_type"),
        )
        .order_by("-pk")[:5]
    )
    return {
        "profile": profile,
        "badges": badges(user),
        "newRequestCount": OrderRequests.objects.filter(tailor=profile, status="pending").count(),
        "activeOrderCount": active.count(),
        "orderCapacity": profile.max_active_orders,
        "dueSoonOrders": overdue,
        "dueSoonOrderCount": len(overdue),
        "recentFeedback": feedback,
        "latestFeedback": feedback[0] if feedback else None,
    }
