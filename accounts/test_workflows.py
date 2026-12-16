from django.test import TestCase
from django.utils.timezone import now

from legacy import models as db

from .models import User


class WorkflowTests(TestCase):
    def setUp(self):
        def account(role):
            return User.objects.create(
                name=role,
                role=role,
                email=role + "@example.org",
                is_active=True,
                must_change_password=False,
                sign_in_tracking_started=True,
                created_at=now(),
            )

        self.customer = account("customer")
        self.tailor = account("tailor")
        self.shop = db.TailorProfiles.objects.create(
            user_id=self.tailor.pk,
            shop_name="Silk House",
            city="Karachi",
            address="Main Road",
            max_active_orders=1,
        )
        self.service = db.TailorServices.objects.create(
            tailor=self.shop,
            garment_type="Kurta",
            specialization="men",
            is_enabled=True,
            base_price=100,
            avg_days=4,
        )
        self.client.force_login(self.customer)

    def save(self, path, **data):
        response = self.client.post(path, data)
        self.assertEqual(response.status_code, 302, response.context and response.context.get("errors"))
        return response

    def make_profile(self):
        self.save(
            "/customer/measurements/",
            action="create_profile",
            profile_name="Mine",
            gender="male",
            unit="inch",
            **{"measurement_names[]": ["Chest"], "measurement_values[]": ["30"]},
        )
        return db.MeasurementProfiles.objects.latest("pk")

    def test_passport(self):
        p = self.make_profile()
        self.assertContains(self.client.get("/customer/measurements/"), "76.20")
        data = {
            "measurement_names[]": ["Chest", "chest"],
            "measurement_values[]": ["1", "2"],
            "action": "add_version",
            "profile_id": p.pk,
        }
        self.assertContains(self.client.post("/customer/measurements/", data), "unique")
        data["measurement_names[]"][1] = "Waist"
        self.save("/customer/measurements/", **data)
        self.assertEqual(db.MeasurementVersions.objects.get().version_no, 2)
        self.save("/customer/styles/", name="Casual", fit="Regular", leg_cut="Straight")
        self.assertContains(self.client.get("/customer/styles/"), "Straight")
        self.save("/customer/permissions/", action="grant", profile_id=p.pk, tailor_id=self.shop.pk)
        self.assertContains(self.client.get("/customer/permissions/"), "Revoke")
        self.save(
            "/customer/permissions/",
            action="revoke",
            permission_id=db.MeasurementPermissions.objects.get().pk,
        )
        self.assertIsNotNone(db.MeasurementPermissions.objects.get().revoked_at)

    def test_browse(self):
        url = "/customer/tailors/"
        self.assertContains(
            self.client.get(url, {"q": "road", "city": "Karachi", "service": "Kurta"}), "Silk House"
        )
        self.assertNotContains(self.client.get(url, {"q": "another"}), "Silk House")
        self.service.is_enabled = False
        self.service.save()
        self.assertNotContains(self.client.get(url), "Silk House")

    def place_order(self):
        p = self.make_profile()
        second = self.make_profile()
        self.assertContains(
            self.client.get("/customer/request/", {"service_id": self.service.pk}), "Silk House"
        )
        data = dict(
            service_id=self.service.pk,
            tailor_id=self.shop.pk,
            measurement_version_id=p.measurementversions_set.get().pk,
            pickup_address="10 Main Road",
            pickup_phone="03001234567",
            stitching_details="Plain",
        )
        data.update(
            {
                "outfits[0][version]": second.measurementversions_set.get().pk,
                "outfits[0][details]": "Blue",
            }
        )
        self.assertContains(self.client.post("/customer/request/", data), "Allow this shop")
        self.save("/customer/request/", share_measurements="1", **data)
        record = db.OrderRequests.objects.get()
        self.assertEqual(record.requestoutfits_set.count(), 2)
        self.assertEqual(db.MeasurementPermissions.objects.count(), 2)
        for action in ["revision_requested", "accepted"]:
            self.client.force_login(self.tailor)
            url = "/tailor/requests/"
            self.assertContains(self.client.get(url), "Kurta")
            self.assertContains(self.client.get(url, {"request_id": record.pk}), "Blue")
            prices = {f"outfit_prices[{i.pk}]": "250.50" for i in record.requestoutfits_set.all()}
            self.save(url, request_id=record.pk, deadline="2035-01-01", pickup_fee="50", **prices)
            self.client.force_login(self.customer)
            self.assertContains(self.client.get("/customer/requests/"), "551.00")
            quote = db.Quotations.objects.latest("pk")
            self.save("/customer/requests/", action=action, quotation_id=quote.pk, request_id=record.pk)
        return db.Orders.objects.get()

    def test_order(self):
        order = self.place_order()
        self.assertContains(self.client.get("/customer/tailors/"), "At capacity")
        for perm in db.MeasurementPermissions.objects.all():
            self.assertContains(
                self.client.post(
                    "/customer/permissions/", {"action": "revoke", "permission_id": perm.pk}
                ),
                "still needs",
            )
        self.assertEqual(order.quotation.amount, 551)

    def deliver(self):
        order = self.place_order()
        self.assertContains(self.client.get("/customer/orders/"), "Waiting for fabric pickup")
        self.save(
            "/customer/orders/", action="create_alteration", issue="Shorten sleeve", order_id=order.pk
        )
        self.client.force_login(self.tailor)
        url = "/tailor/orders/"
        self.assertContains(self.client.get(url, {"order_id": order.pk}), "View order measurements")
        self.assertContains(self.client.get("/tailor/measurements/", {"order_id": order.pk}), "Chest")
        for action, status in [
            ("save_fabric", ""),
            ("update_status", "cutting"),
            ("update_status", "ready"),
        ]:
            self.assertEqual(
                self.client.post(
                    url, dict(action=action, status=status, order_id=order.pk)
                ).status_code,
                200,
            )
        for action in ("dispatch_pickup", "save_fabric"):
            self.save(url, action=action, order_id=order.pk)
        for status in ("cutting", "stitching", "ready", "delivered"):
            self.save(url, action="update_status", status=status, order_id=order.pk)
        self.assertEqual(order.orderstatushistory_set.count(), 5)
        self.client.force_login(self.customer)
        self.assertContains(self.client.get("/customer/orders/"), "Delivered")
        return order

    def test_delivery(self):
        self.deliver()

    def test_reviews(self):
        from .overview import badges

        order = self.deliver()
        self.assertEqual(badges(self.customer), {"feedback": 1})
        url = "/customer/feedback/"
        self.assertContains(self.client.get(url), 'name="rating"', count=5)
        self.assertFalse(badges(self.customer))
        self.save(url, order_id=order.pk, action="save_feedback", rating=5)
        self.assertContains(self.client.get("/customer/tailors/"), "5.0/5")
        self.client.force_login(self.tailor)
        key = db.AlterationRequests.objects.get().pk
        url = "/tailor/alterations/"
        self.assertContains(self.client.get(url, {"alteration_id": key}), "Shorten sleeve")
        self.assertNotIn("alterations", badges(self.tailor))
        self.assertContains(self.client.post(url, {"alteration_id": key, "status": "done"}), "one step")
        for status in ("in_progress", "done"):
            self.save(url, alteration_id=key, status=status)
        self.save("/tailor/dashboard/", dismiss_feedback_id=db.FitFeedback.objects.get().pk)
        self.assertNotContains(self.client.get("/tailor/dashboard/"), "Latest fit feedback")

    def test_shop(self):
        self.client.force_login(self.tailor)
        data = dict(
            shop_name="New Shop", address="12 Market Road", city="Karachi", max_active_orders=11
        )
        self.assertContains(self.client.post("/tailor/profile/", data), "whole number")
        data["max_active_orders"] = 5
        self.save("/tailor/profile/", **data)
        self.save("/tailor/services/", specialization_mode="both")
        self.assertContains(self.client.get("/tailor/services/"), "checked")
        self.save("/tailor/services/", specialization_mode="women")
        self.service.refresh_from_db()
        self.assertFalse(self.service.is_enabled)
        self.assertEqual(self.service.base_price, 100)

    def test_admin(self):
        from django.test import Client

        self.place_order()
        url = "/admin/account-access/"
        self.assertRedirects(self.client.get(url), "/dashboard/", fetch_redirect_response=False)
        admin = User.objects.create(
            name="Owner",
            role="admin",
            email="admin@example.org",
            is_active=True,
            must_change_password=False,
            sign_in_tracking_started=True,
            created_at=now(),
        )
        client = Client()
        client.force_login(admin)
        for view in ("overview", "customers", "tailors", "services"):
            self.assertEqual(client.get("/admin/dashboard/", {"view": view}).status_code, 200)
        self.assertContains(client.get(url, {"user_id": self.tailor.pk}), "Last order activity")
        data = dict(user_id=self.customer.pk, action="deactivate", expected_status=1)
        self.assertContains(client.post(url, data), "Enter a reason")
        data["reason"] = "Test reason"
        self.assertContains(client.post(url, data, follow=True), "Test reason")
        self.assertIn("deactivated", self.client.get("/dashboard/").url)
        data["action"] = "activate"
        self.assertContains(client.post(url, data, follow=True), "Review it again")
        self.assertEqual(db.AccountAccessHistory.objects.count(), 1)
        data["expected_status"] = 0
        client.post(url, data)
        self.assertEqual(db.AccountAccessHistory.objects.count(), 2)
        self.assertIn("/accounts/login/", self.client.get("/dashboard/").url)

    def test_private_reference(self):
        from io import BytesIO
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from django.core.files.uploadedfile import SimpleUploadedFile
        from PIL import Image

        profile = self.make_profile()
        data = dict(
            service_id=self.service.pk,
            tailor_id=self.shop.pk,
            measurement_version_id=profile.measurementversions_set.get().pk,
            share_measurements=1,
            pickup_address="10 Main Road",
            pickup_phone="03001234567",
            stitching_details="Plain",
        )
        url = "/customer/request/"
        with (
            TemporaryDirectory() as temp,
            self.settings(PRIVATE_STORAGE=Path(temp), PHP_STORAGE=Path(temp)),
        ):
            data["reference_image"] = SimpleUploadedFile("not.jpg", b"not an image", "image/jpeg")
            self.assertContains(self.client.post(url, data), "valid JPG")
            self.assertFalse(db.MeasurementPermissions.objects.exists())
            stream = BytesIO()
            Image.new("RGB", (10, 10), "navy").save(stream, "PNG")
            data["reference_image"] = SimpleUploadedFile("test.png", stream.getvalue(), "image/png")
            self.save(url, **data)
            record = db.OrderRequests.objects.get()
            image = f"/reference-image/?request_id={record.pk}"
            response = self.client.get(image)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertEqual(b"".join(response.streaming_content), stream.getvalue())
            self.client.force_login(self.tailor)
            response = self.client.get(image)
            self.assertEqual(response.status_code, 200)
            response.close()
            stranger = User.objects.create(
                name="Other",
                role="customer",
                email="other@example.org",
                is_active=True,
                must_change_password=False,
                sign_in_tracking_started=True,
                created_at=now(),
            )
            self.client.force_login(stranger)
            self.assertEqual(self.client.get(image).status_code, 404)
            self.assertEqual(self.client.post(url, data | {"reference_image": ""}).status_code, 200)
            self.assertEqual(db.OrderRequests.objects.count(), 1)

    def test_versions_after_order(self):
        order = self.place_order()
        version = order.measurement_version
        self.save(
            "/customer/measurements/",
            action="add_version",
            profile_id=version.profile_id,
            **{"measurement_names[]": ["Chest"], "measurement_values[]": ["99"]},
        )
        self.client.force_login(self.tailor)
        url = "/tailor/measurements/"
        self.assertContains(self.client.get(url, {"order_id": order.pk}), "76.20")
        self.assertContains(self.client.get(url, {"profile_id": version.profile_id}), "99.00")
        self.assertEqual(
            self.client.get(url, {"order_id": order.pk, "outfit_id": 9999}).status_code, 404
        )

    def test_decline(self):
        p = self.make_profile()
        self.save(
            "/customer/request/",
            service_id=self.service.pk,
            tailor_id=self.shop.pk,
            measurement_version_id=p.measurementversions_set.get().pk,
            share_measurements=1,
            pickup_address="10 Main Road",
            pickup_phone="03001234567",
            stitching_details="Plain",
        )
        record = db.OrderRequests.objects.get()
        self.client.force_login(self.tailor)
        key = record.requestoutfits_set.get().pk
        self.save(
            "/tailor/requests/",
            request_id=record.pk,
            deadline="2035-01-01",
            pickup_fee="0",
            **{f"outfit_prices[{key}]": "200"},
        )
        quote = db.Quotations.objects.get()
        self.client.force_login(self.customer)
        self.save("/customer/requests/", action="rejected", quotation_id=quote.pk, request_id=record.pk)
        self.assertFalse(db.Orders.objects.exists())
        self.client.force_login(self.tailor)
        self.assertContains(self.client.get("/tailor/requests/"), "dismiss_decline_id")
        self.save("/tailor/requests/", dismiss_decline_id=quote.pk)
        self.assertNotContains(self.client.get("/tailor/requests/"), "dismiss_decline_id")

    def test_invalid_additional_outfit_rolls_back(self):
        profile = self.make_profile()
        data = dict(
            service_id=self.service.pk,
            tailor_id=self.shop.pk,
            measurement_version_id=profile.measurementversions_set.get().pk,
            share_measurements=1,
            pickup_address="10 Main Road",
            pickup_phone="03001234567",
            stitching_details="Plain",
        )
        data.update(
            {"outfits[1][version]": 99999, "outfits[1][details]": "", "outfits[1][style]": 99999}
        )
        response = self.client.post("/customer/request/", data)
        self.assertContains(response, "Describe this outfit")
        self.assertContains(response, "Choose a saved style")
        self.assertFalse(db.MeasurementPermissions.objects.exists())
        self.assertFalse(db.OrderRequests.objects.exists())

    def test_legacy_tailor_fabric(self):
        profile = self.make_profile()
        record = db.OrderRequests.objects.create(
            customer_id=self.customer.pk,
            tailor=self.shop,
            service=self.service,
            profile=profile,
            fabric_source="tailor",
            status="pending",
            created_at=now(),
            stitching_details="Linen",
        )
        self.client.force_login(self.tailor)
        self.save("/tailor/requests/", request_id=record.pk, amount="2300.00", deadline="2035-01-01")
        self.client.force_login(self.customer)
        self.save(
            "/customer/requests/",
            action="accepted",
            request_id=record.pk,
            quotation_id=db.Quotations.objects.get().pk,
        )
        order = db.Orders.objects.get()
        self.client.force_login(self.tailor)
        url = "/tailor/orders/"
        data = dict(order_id=order.pk, action="save_fabric", quantity="2.5", source="customer")
        self.assertContains(self.client.post(url, data), "arranged by the tailor")
        data.update(source="tailor", received_at="2026-12-01T11:30")
        self.save(url, **data)
        self.save(url, order_id=order.pk, action="update_status", status="cutting")
        self.assertContains(self.client.get(url), "11:30 am")

    def test_role_boundaries(self):
        for path in [
            "/admin/dashboard/",
            "/admin/account-access/",
            "/tailor/requests/",
            "/tailor/orders/",
        ]:
            self.assertRedirects(self.client.get(path), "/dashboard/", fetch_redirect_response=False)
        self.client.force_login(self.tailor)
        for path in [
            "/customer/measurements/",
            "/customer/orders/",
            "/customer/permissions/",
            "/admin/",
        ]:
            self.assertRedirects(self.client.get(path), "/dashboard/", fetch_redirect_response=False)
