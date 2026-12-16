from django.http import HttpResponseRedirect

from legacy.models import TailorProfiles, TailorServices

from .workspace import number, owned, require, workspace

CITIES = (
    "Faisalabad",
    "Gujranwala",
    "Hyderabad",
    "Islamabad",
    "Karachi",
    "Lahore",
    "Multan",
    "Peshawar",
    "Quetta",
    "Rawalpindi",
    "Sialkot",
)
CHOICES = {
    "women": dict(
        title="Women's Tailoring",
        desc="Kameez, shalwar, trousers, formal suits, and custom women’s outfits.",
    ),
    "men": dict(
        title="Men's Tailoring",
        desc="Shalwar kameez, kurtas, dress shirts, trousers, waistcoats, and men’s suits.",
    ),
    "both": dict(
        title="Both (Men's & Women's Tailoring)",
        desc="Accept custom stitching requests across both men’s and women’s categories.",
    ),
}


@workspace("tailor")
def profile(request, ctx, post):
    if post is not None:
        values = {
            key: post.get(key, "").strip()
            for key in ("shop_name", "city", "address", "max_active_orders")
        }
        require(
            2 <= len(values["shop_name"].encode()) <= 120,
            "Shop name must be between 2 and 120 characters.",
            "shop_name",
        )
        require(values["city"] in CITIES, "Select a city from the list.", "city")
        address = values["address"]
        require(
            5 <= len(address.encode()) <= 255,
            "Address must be between 5 and 255 characters.",
            "address",
        )
        require(
            any(c.isalpha() for c in address),
            "Enter a shop address that includes a street, area, or landmark.",
            "address",
        )
        require(
            1 <= number(values["max_active_orders"]) <= 10,
            "Enter a whole number from 1 to 10.",
            "max_active_orders",
        )
        _, created = TailorProfiles.objects.update_or_create(user_id=request.user.pk, defaults=values)
        return HttpResponseRedirect("?saved=" + ("created" if created else "updated"))
    shop = request.shop
    saved = shop.city.strip() if shop else ""
    selected = next((c for c in CITIES if c.lower() == saved.lower()), "")
    ctx.update(
        profile=shop,
        savedCity=saved,
        selectedCity=selected,
        cities=CITIES,
        values=request.POST
        or dict(
            shop_name=shop.shop_name if shop else "",
            city=selected,
            address=shop.address if shop else "",
            max_active_orders=shop.max_active_orders if shop else 10,
        ),
    )
    if request.GET.get("saved") in ("created", "updated"):
        ctx["successMessage"] = f"Shop profile {request.GET['saved']} successfully."


@workspace("tailor")
def services(request, ctx, post):
    rows = TailorServices.objects.filter(tailor=request.shop, specialization__isnull=False)
    if post is not None:
        mode = post.get("specialization_mode")
        require(mode in CHOICES, "Select Women's Tailoring, Men's Tailoring, or Both.")
        shop = owned(TailorProfiles.objects.select_for_update(), request.shop.pk)
        rows.update(is_enabled=0)
        for key in ("women", "men") if mode == "both" else (mode,):
            values = dict(garment_type=CHOICES[key]["title"], is_enabled=1)
            TailorServices.objects.update_or_create(
                tailor=shop,
                specialization=key,
                defaults=values,
                create_defaults=dict(values, base_price=0, avg_days=1),
            )
        return HttpResponseRedirect("?saved=1")
    enabled = list(rows.filter(is_enabled=1).values_list("specialization", flat=True))
    ctx.update(
        choicesMeta=CHOICES,
        selectedMode="both" if len(enabled) == 2 else next(iter(enabled), ""),
        saved=request.GET.get("saved") == "1",
        error=ctx["errors"].get("form"),
    )
