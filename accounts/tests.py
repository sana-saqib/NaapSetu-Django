import bcrypt
from django.template.loader import render_to_string
from django.test import Client, SimpleTestCase, TestCase
from django.utils import timezone

from .models import User
from .overview import progress


class AuthenticationTests(TestCase):
    def test_admin_creation_and_login(self):
        account = User.objects.create_superuser("owner@example.org", "example-password", name="Owner")
        self.assertTrue(account.is_active)
        self.assertEqual(account.role, "admin")
        self.assertTrue(self.client.login(username=account.email, password="example-password"))
        self.assertRedirects(self.client.get("/dashboard/"), "/admin/dashboard/")

    def test_pages_and_csrf(self):
        for path in ["/", "/accounts/login/", "/accounts/register/"]:
            self.assertEqual(self.client.get(path).status_code, 200)
            if path != "/":
                self.assertEqual(Client(enforce_csrf_checks=True).post(path).status_code, 403)

    def test_legacy_login(self):
        password = bcrypt.hashpw(b"password", bcrypt.gensalt(4)).decode().replace("$2b$", "$2y$")
        user = User.objects.create(
            name="Test",
            email="test@example.org",
            role="customer",
            password=password,
            is_active=True,
            must_change_password=False,
            created_at=timezone.now(),
            sign_in_tracking_started=True,
        )
        data = {"username": user.email, "password": "password"}
        self.assertEqual(self.client.post("/accounts/login/", data).status_code, 302)
        self.assertRedirects(
            self.client.get("/dashboard/"), "/customer/dashboard/", fetch_redirect_response=False
        )
        user.refresh_from_db()
        self.assertIsNotNone(user.last_login)
        user.is_active = False
        user.save()
        self.assertIn("/accounts/login/", self.client.get("/dashboard/").url)
        self.assertContains(self.client.post("/accounts/login/", data), "account is deactivated")

    def test_registration(self):
        data = dict(name="Test", email="test@example.org", role="tailor")
        for role, password in [("admin", "password"), ("customer", "é" * 37), ("tailor", "password")]:
            data.update(role=role, password=password, password_confirmation=password)
            response = self.client.post("/accounts/register/", data, follow=True)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(User.objects.count(), int(role == "tailor"))
        self.assertTrue(User.objects.get().check_password("password"))


class DashboardTests(SimpleTestCase):
    def test_progress_and_escaping(self):
        order = dict(
            status="confirmed",
            pickup="Address",
            received=None,
            pickup_dispatched_at=True,
            order_id=9,
            shop_name="<shop>",
        )
        progress(order)
        self.assertEqual(order["steps"][1], ("Fabric pickup", "is-current"))
        html = render_to_string("accounts/customer_overview.html", {"orders": [order]})
        self.assertIn("ORD-0009", html)
        self.assertIn("&lt;shop&gt;", html)
        self.assertIn("Pickup person on the way", html)
        order.update(received=True, status="cutting")
        progress(order)
        self.assertEqual(order["steps"][1][1], "is-done")
        self.assertEqual(order["steps"][2][1], "is-current")

    def test_feedback(self):
        feedback = dict(order_id=3, rating=4, feedback_id=7)
        html = render_to_string(
            "accounts/tailor_overview.html", {"latestFeedback": feedback, "recentFeedback": [feedback]}
        )
        self.assertIn("★★★★☆", html)
        self.assertIn("dismiss_feedback_id", html)
