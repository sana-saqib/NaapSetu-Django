import re
import secrets

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import F, OuterRef
from django.http import FileResponse, Http404, HttpResponseRedirect
from django.utils.timezone import now
from PIL import Image

from legacy import models as db

from .browse import at_capacity, available_services
from .passport import grant
from .workspace import Invalid, number, owned, require, workspace


def image_path(upload):
    message = "Choose a valid JPG, PNG or WebP image up to 5 MB."
    require(0 < upload.size <= 5 * 1024 * 1024, message, "reference_image")
    try:
        with Image.open(upload, formats=["JPEG", "PNG", "WEBP"]) as image:
            require(
                max(image.size) <= 5000,
                "The uploaded file must be a valid JPG, PNG or WebP image (max 5,000 × 5,000 pixels).",
                "reference_image",
            )
            ext = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[image.format]
            image.load()
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
        raise Invalid(message, "reference_image")
    upload.seek(0)
    return f"request-images/{secrets.token_hex(20)}.{ext}"


@login_required
def reference_image(request):
    query = db.OrderRequests.objects.all()
    if request.user.role == "customer":
        query = query.filter(customer_id=request.user.pk)
    elif request.user.role == "tailor":
        query = query.filter(tailor__user_id=request.user.pk)
    else:
        raise PermissionDenied
    rel = owned(query, request.GET.get("request_id")).reference_image_path or ""
    if not re.fullmatch(r"request-images/[a-f0-9]{40}\.(jpg|png|webp)", rel):
        raise Http404
    for root in (settings.PRIVATE_STORAGE, settings.PHP_STORAGE):
        path = root / rel
        try:
            readable = path.resolve().is_relative_to(root.resolve()) and path.is_file()
            if not readable:
                continue
            stream = path.open("rb")
        except (PermissionError, FileNotFoundError):
            continue
        else:
            response = FileResponse(stream, filename="reference" + path.suffix)
            response["Cache-Control"] = "private, no-store, max-age=0"
            response["Referrer-Policy"] = "no-referrer"
            return response
    raise Http404


def current_versions(user):
    latest = db.MeasurementVersions.objects.filter(profile_id=OuterRef("profile_id")).order_by(
        "-version_no"
    )
    return (
        db.MeasurementVersions.objects.filter(profile__customer_id=user.pk, pk=latest.values("pk")[:1])
        .annotate(profile_name=F("profile__profile_name"))
        .order_by("profile_name", "pk")
    )


def extras(data):
    rows = {}
    for key in data:
        match = re.fullmatch(r"outfits\[([0-9]+)\]\[(version|style|details)\]", key)
        if match:
            rows.setdefault(match[1], {})[match[2]] = (
                data[key].strip()
                if match[2] == "details"
                else (number(data[key]) or (None if not data[key] else -1))
            )
    return list(rows.values())


@workspace("customer", "requests")
def request(req, ctx, post):
    versions = current_versions(req.user)
    styles = db.StyleProfiles.objects.filter(customer_id=req.user.pk).order_by("name")
    data = req.POST if req.method == "POST" else req.GET
    services = (
        available_services()
        .annotate(
            shop_name=F("tailor__shop_name"), city=F("tailor__city"), address=F("tailor__address")
        )
        .order_by("shop_name", "garment_type", "pk")
    )
    extra = ctx.setdefault("extraOutfits", extras(req.POST))
    if post is not None:
        address = post.get("pickup_address", "").strip()
        phone = post.get("pickup_phone", "").strip()
        require(
            10 <= len(address) <= 500,
            "Enter your full pickup address in 10 to 500 characters.",
            "pickup_address",
        )
        require(
            re.fullmatch("03[0-9]{9}", phone),
            "Enter an 11-digit mobile number starting with 03.",
            "pickup_phone",
        )
        require(
            post.get("share_measurements") == "1",
            "Allow this shop to view the selected measurements before submitting.",
            "share_measurements",
        )
        require(
            number(post.get("tailor_id")) and number(post.get("service_id")),
            "Choose a garment service from the selected shop.",
            "service_id",
        )
        shop = owned(db.TailorProfiles.objects.select_for_update(), post.get("tailor_id"))
        service = (
            services.select_for_update().filter(tailor=shop, pk=number(post.get("service_id"))).first()
        )
        require(service, "Choose a service that belongs to the selected shop.", "service_id")
        require(
            not at_capacity(shop),
            "This shop is at capacity. Choose another tailor or try again later.",
            "service_id",
        )
        require(len(extra) <= 9, "Send up to ten outfits per request.")
        rows = [
            dict(
                version=number(post.get("measurement_version_id")),
                style=post.get("style_id", ""),
                details=post.get("stitching_details", "").strip(),
            ),
            *extra,
        ]
        outfits = []
        for index, row in enumerate(rows, 1):
            version = versions.select_for_update().filter(pk=row.get("version")).first()
            style = styles.filter(pk=number(row["style"])).first() if row.get("style") else None
            valid_details = 0 < len(row.get("details", "")) <= 4000
            if index == 1:
                require(
                    version,
                    "Choose the current measurements for one of your profiles.",
                    "measurement_version_id",
                )
                require(
                    not row.get("style") or style,
                    "Choose one of your style profiles or leave it empty.",
                    "style_id",
                )
                require(
                    valid_details,
                    "Describe what you want stitched in up to 4,000 characters.",
                    "stitching_details",
                )
            else:
                errors = row["itemErrors"] = []
                if not version:
                    errors.append("Choose the current measurements for one of your profiles.")
                if row.get("style") and not style:
                    errors.append("Choose a saved style from your account or leave it empty.")
                if not valid_details:
                    errors.append("Describe this outfit in up to 4,000 characters.")
                if errors:
                    continue
            grant(version.profile, shop)
            outfits.append(
                db.RequestOutfits(
                    position=index,
                    measurement_version=version,
                    style=style,
                    stitching_details=row["details"],
                )
            )
        require(len(outfits) == len(rows), "Check the details for the additional outfits.")
        upload = req.FILES.get("reference_image")
        rel = image_path(upload) if upload else None
        fabric = {}
        for key, limit in (("fabric_type", 80), ("fabric_color", 80), ("fabric_preferences", 2000)):
            value = post.get(key, "").strip()
            require(len(value) <= limit, "Fabric preferences are too long.")
            fabric[key] = value or None
        first = outfits[0]
        record = db.OrderRequests.objects.create(
            customer_id=req.user.pk,
            tailor=shop,
            service=service,
            profile=first.measurement_version.profile,
            style=first.style,
            stitching_details=first.stitching_details,
            fabric_source="customer",
            status="pending",
            created_at=now(),
            pickup_address=address,
            pickup_phone=phone,
            reference_image_path=rel,
            **fabric,
        )
        for item in outfits:
            item.request = record
        db.RequestOutfits.objects.bulk_create(outfits)
        if rel:
            path = settings.PRIVATE_STORAGE / rel
            try:
                path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with path.open("xb") as output:
                    try:
                        path.chmod(0o600)
                        for chunk in upload.chunks():
                            output.write(chunk)
                        output.flush()
                    except OSError:
                        path.unlink(missing_ok=True)
                        raise
            except OSError as error:
                raise Invalid(
                    "The reference image could not be saved. Please try again.", "reference_image"
                ) from error
        return HttpResponseRedirect(f"?service_id={service.pk}&created=1")
    shops = {}
    selected = None
    for item in services:
        shop = shops.setdefault(item.tailor_id, item.tailor)
        if not hasattr(shop, "services"):
            shop.services = []
        shop.services.append(item)
        if item.pk == number(data.get("service_id")):
            selected = item
    if req.method == "GET":
        if "service_id" in data and not selected:
            raise Http404
        if "service_id" not in data and "tailor_id" in data and number(data["tailor_id"]) not in shops:
            raise Http404
    ctx.update(
        services=services,
        shops=shops.values(),
        service=selected,
        selectedServiceId=selected and selected.pk,
        selectedTailorId=selected.tailor_id if selected else number(data.get("tailor_id")),
        outfitVersions=versions,
        styleProfiles=styles,
        extraOutfits=extra[:9],
        pickupAddress=req.POST.get("pickup_address", ""),
        pickupPhone=req.POST.get("pickup_phone", ""),
        shareMeasurements=req.POST.get("share_measurements") == "1",
        formValues=dict(
            stitching_details=req.POST.get("stitching_details", ""),
            measurement_version_id=number(req.POST.get("measurement_version_id")),
            style_id=number(req.POST.get("style_id")),
        ),
    )
    if req.GET.get("created") == "1":
        ctx["successMessage"] = "Stitching request submitted. It is now pending a quotation."
