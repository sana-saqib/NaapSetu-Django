import re

from django.db.models import Avg, Count

from legacy.models import FitFeedback, Orders, TailorServices

from .workspace import workspace


def available_services():
    return TailorServices.objects.filter(
        tailor__user__is_active=True, is_enabled=True, specialization__isnull=False
    ).select_related("tailor")


def at_capacity(shop):
    return (
        Orders.objects.filter(quotation__request__tailor=shop).exclude(status="delivered").count()
        >= shop.max_active_orders
    )


def natural(value):
    return [int(part) if part.isdecimal() else part.casefold() for part in re.split(r"(\d+)", value)]


@workspace("customer")
def tailors(request, ctx, post):
    services = list(available_services().order_by("tailor__shop_name", "garment_type", "pk"))
    cities = sorted({s.tailor.city for s in services}, key=natural)
    types = sorted({s.garment_type for s in services}, key=natural)
    city = request.GET.get("city", "")
    service = request.GET.get("service", "")
    city = city if city in cities else ""
    service = service if service in types else ""
    query = request.GET.get("q", "").strip()
    needle = query.casefold()
    active = dict(
        Orders.objects.exclude(status="delivered")
        .values_list("quotation__request__tailor_id")
        .annotate(total=Count("pk"))
    )
    reviews = {
        r["order__quotation__request__tailor_id"]: r
        for r in FitFeedback.objects.filter(order__status="delivered")
        .values("order__quotation__request__tailor_id")
        .annotate(average=Avg("rating"), total=Count("pk"))
    }
    shops = {}
    for item in services:
        shop = item.tailor
        if (
            city
            and shop.city.casefold() != city.casefold()
            or service
            and item.garment_type.casefold() != service.casefold()
        ):
            continue
        if shop.pk not in shops:
            shop.services = []
            shop.initials = "".join(w[0].upper() for w in shop.shop_name.split()[:2]) or "NS"
            shop.full = active.get(shop.pk, 0) >= shop.max_active_orders
            shop.rating_count = reviews.get(shop.pk, {}).get("total", 0)
            shop.average_rating = reviews.get(shop.pk, {}).get("average")
            shops[shop.pk] = shop
        shops[shop.pk].services.append(item)
    results = []
    for shop in shops.values():
        garments = " ".join(s.garment_type for s in shop.services)
        if needle in f"{shop.shop_name} {shop.city} {shop.address} {garments}".casefold():
            shop.score = (
                0 if needle in shop.shop_name.casefold() else 1 if needle in garments.casefold() else 2
            )
            results.append(shop)
    if query:
        results.sort(key=lambda s: (s.score, natural(s.shop_name)))
    ctx.update(
        query=query,
        selectedCity=city,
        selectedService=service,
        cities=cities,
        serviceTypes=types,
        filteredShops=results,
    )
    if post is not None:
        from django.http import HttpResponseNotAllowed

        return HttpResponseNotAllowed(["GET"])
