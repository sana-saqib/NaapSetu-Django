import re
from decimal import ROUND_HALF_UP, Decimal

from django.db.models import F, Q
from django.http import Http404
from django.http import HttpResponseRedirect as redirect
from django.utils.timezone import now

from legacy.models import (
    MeasurementPermissions,
    MeasurementProfiles,
    MeasurementValues,
    MeasurementVersions,
    Orders,
    RequestOutfits,
    StyleProfiles,
    TailorProfiles,
)

from .workspace import number, owned, require, workspace


def measurement_rows(data):
    names, amounts = data.getlist("measurement_names[]"), data.getlist("measurement_values[]")
    unit = data.get("unit", "cm")
    error = "Enter 1–30 measurement names and positive values, with up to two decimal places."
    require(len(names) == len(amounts) <= 30 and unit in ("inch", "cm"), error, "measurements")
    rows = {}
    seen = set()
    for name, value in zip(names, amounts):
        name, value = name.strip(), value.strip()
        if not name and not value:
            continue
        require(
            re.fullmatch(r"[^\W_][\w -]{0,49}", name)
            and re.fullmatch(r"[0-9]{1,3}(?:\.[0-9]{1,2})?", value),
            error,
            "measurements",
        )
        cm = Decimal(value) * (Decimal("2.54") if unit == "inch" else 1)
        require(
            0 < cm <= Decimal("999.99"),
            "Each measurement must be greater than 0 and no more than 999.99 cm (393.69 inches).",
            "measurements",
        )
        require(
            name.casefold() not in seen,
            "Each measurement name must be unique within a version.",
            "measurements",
        )
        seen.add(name.casefold())
        rows[name] = cm.quantize(Decimal(".01"), ROUND_HALF_UP)
    require(rows, "Add at least one measurement.", "measurements")
    return rows


def profile_name(data, key):
    name = data.get(key, "").strip()
    require(2 <= len(name) <= 80, "Profile name must be between 2 and 80 characters.", key)
    return name


@workspace("customer")
def measurements(request, ctx, post):
    profiles = MeasurementProfiles.objects.filter(customer_id=request.user.pk).order_by("-pk")
    if post is not None:
        create = post.get("action") == "create_profile"
        if create:
            name = profile_name(post, "profile_name")
            require(post.get("gender") in ("male", "female"), "Select a profile category.", "gender")
            profile = profiles.create(
                customer_id=request.user.pk, gender=post["gender"], profile_name=name
            )
        else:
            if post.get("action") != "add_version":
                raise Http404
            profile = owned(profiles.select_for_update(), post.get("profile_id"))
        rows = measurement_rows(post)
        versions = MeasurementVersions.objects.filter(profile=profile)
        latest = versions.order_by("-version_no").first()
        version = versions.create(
            profile=profile, version_no=latest.version_no + 1 if latest else 1, created_at=now()
        )
        MeasurementValues.objects.bulk_create(
            [
                MeasurementValues(version=version, measurement_name=k, value_cm=v)
                for k, v in rows.items()
            ]
        )
        old = (
            versions.exclude(pk=version.pk)
            .exclude(pk__in=RequestOutfits.objects.values("measurement_version_id"))
            .exclude(pk__in=Orders.objects.values("measurement_version_id"))
        )
        MeasurementValues.objects.filter(version__in=old).delete()
        old.delete()
        return redirect(f"?saved={'profile' if create else 'version'}&profile={profile.pk}")
    profiles = list(profiles)
    key = number(request.POST.get("profile_id") or request.GET.get("profile"))
    profile = next((p for p in profiles if p.pk == key), profiles[0] if profiles else None)
    create = not profile or "new" in request.GET or request.POST.get("action") == "create_profile"
    version = (
        None
        if create
        else MeasurementVersions.objects.filter(profile=profile).order_by("-version_no").first()
    )
    rows = [{"name": n} for n in ("Chest", "Waist", "Sleeve")]
    if version:
        rows = list(
            MeasurementValues.objects.filter(version=version)
            .order_by("measurement_name")
            .values("value_cm", name=F("measurement_name"))
        )
    if request.POST:
        rows = [
            dict(name=n, value_cm=v)
            for n, v in zip(
                request.POST.getlist("measurement_names[]"),
                request.POST.getlist("measurement_values[]"),
            )
        ][:30]
    ctx.update(
        profiles=profiles,
        selectedProfile=profile,
        selectedVersion=version,
        isCreating=create,
        displayUnit="inch" if request.POST.get("unit") == "inch" else "cm",
        visible=max(3, len(rows)),
        inputRows=rows + [{}] * (30 - len(rows)),
        permissions=MeasurementPermissions.objects.filter(profile=profile, revoked_at=None)
        .values(shop_name=F("tailor__shop_name"))
        .distinct(),
        successMessage={
            "profile": "Measurement profile created.",
            "version": "Measurements saved.",
        }.get(request.GET.get("saved")),
    )


CHOICES = {
    "neckline": ["Round", "V-neck", "Boat", "Collar", "Other"],
    "sleeve_length": ["Sleeveless", "Short", "Elbow", "Three-quarter", "Full"],
    "fit": ["Slim", "Regular", "Relaxed"],
    "leg_cut": ["Straight", "Tapered", "Wide-leg"],
    "waistband": ["Fixed", "Elastic", "Drawstring"],
}


@workspace("customer")
def styles(request, ctx, post):
    profiles = StyleProfiles.objects.filter(customer_id=request.user.pk).order_by("-pk")
    key = request.POST.get("style_id") if request.POST else request.GET.get("edit")
    style = owned(profiles, key) if key else None
    if post is not None:
        name = profile_name(post, "name")
        prefs = {
            k: post[k].strip()
            for k in [*CHOICES, "embroidery", "other_notes"]
            if post.get(k, "").strip()
        }
        for k, options in CHOICES.items():
            require(k not in prefs or prefs[k] in options, "Choose a valid option.", k)
        require(
            len(prefs.get("embroidery", "")) <= 120,
            "Embroidery preference must be 120 characters or fewer.",
            "embroidery",
        )
        require(
            len(prefs.get("other_notes", "")) <= 1000,
            "Additional details must be 1,000 characters or fewer.",
            "other_notes",
        )
        require(prefs, "Choose or describe at least one style preference.", "preferences")
        if style:
            profiles.filter(pk=style.pk).update(name=name, preferences=prefs)
            return redirect("?saved=updated")
        profiles.create(customer_id=request.user.pk, name=name, preferences=prefs)
        return redirect("?saved=1")
    for item in profiles:
        garment = ("kurtas", "suits", "shirts")[(item.pk - 1) % 3]
        item.image = f"assets/images/fabric-{garment}.jpg"
    ctx.update(
        editId=style.pk if style else None,
        choices=CHOICES,
        styleProfiles=profiles,
        showStyleForm=style or request.POST or "new" in request.GET,
        formValues=request.POST or (dict(style.preferences, name=style.name) if style else {}),
        successMessage={"1": "Style profile saved.", "updated": "Style profile updated."}.get(
            request.GET.get("saved")
        ),
    )


def grant(profile, shop):
    return MeasurementPermissions.objects.get_or_create(
        profile=profile, tailor=shop, revoked_at=None, defaults={"granted_at": now()}
    )[1]


@workspace("customer")
def permissions(request, ctx, post):
    profiles = MeasurementProfiles.objects.filter(customer_id=request.user.pk).order_by(
        "profile_name", "pk"
    )
    shops = TailorProfiles.objects.order_by("shop_name", "pk")
    active = MeasurementPermissions.objects.filter(
        profile__customer_id=request.user.pk, revoked_at=None
    )
    if post is not None:
        if post.get("action") == "grant":
            require(
                number(post.get("profile_id")), "Choose one of your measurement profiles.", "profile_id"
            )
            require(number(post.get("tailor_id")), "Choose a tailor.", "tailor_id")
            shop = owned(shops.select_for_update(), post.get("tailor_id"))
            profile = owned(profiles.select_for_update(), post.get("profile_id"))
            require(grant(profile, shop), "This tailor already has access to that profile.")
            return redirect("?saved=granted")
        require(post.get("action") == "revoke", "Choose a valid permission action.")
        permission = owned(active.select_for_update(), post.get("permission_id"))
        shop = owned(shops.select_for_update(), permission.tailor_id)
        blocking = (
            Orders.objects.filter(quotation__request__tailor=shop)
            .exclude(status="delivered")
            .filter(
                Q(measurement_version__profile_id=permission.profile_id)
                | Q(
                    quotation__request__requestoutfits__measurement_version__profile_id=permission.profile_id
                )
            )
            .first()
        )
        if blocking:
            require(
                False,
                f"This tailor still needs this profile for Order #{blocking.pk}. You can revoke access once all active orders using it are delivered.",
            )
        active.filter(pk=permission.pk).update(revoked_at=now())
        return redirect("?saved=revoked")
    ctx.update(
        profiles=profiles,
        tailors=shops,
        selectedProfileId=number(request.POST.get("profile_id")),
        selectedTailorId=number(request.POST.get("tailor_id")),
        activePermissions=active.annotate(
            profile_name=F("profile__profile_name"),
            shop_name=F("tailor__shop_name"),
            city=F("tailor__city"),
        ).order_by("profile_name", "shop_name", "-pk"),
        successMessage={
            "granted": "Measurement access granted to the tailor.",
            "revoked": "Measurement access revoked.",
        }.get(request.GET.get("saved")),
    )
