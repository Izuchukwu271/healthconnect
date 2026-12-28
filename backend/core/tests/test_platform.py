from django.core.cache import cache
from rest_framework.test import APITestCase

PASSWORD = "Str0ng-Pass-2026"


class PlatformTests(APITestCase):
    def setUp(self):
        cache.clear()  # reset rate limiting between tests

    def register(self, facility, username):
        return self.client.post("/api/v1/facilities/register/", {
            "facility_name": facility, "kind": "hospital",
            "username": username, "password": PASSWORD})

    def login(self, username):
        response = self.client.post("/api/v1/auth/login/",
                                    {"username": username, "password": PASSWORD})
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.data['access']}")

    def add_user(self, username, role="clinician", **extra):
        return self.client.post("/api/v1/users/", {
            "username": username, "password": PASSWORD, "role": role, **extra})

    def test_register_login_and_profile(self):
        self.assertEqual(self.register("Alpha", "alpha").status_code, 201)
        self.login("alpha")
        self.assertEqual(self.client.get("/api/v1/me/").data["role"], "admin")

    def test_duplicate_facility_rejected(self):
        self.register("Alpha", "alpha")
        self.assertEqual(self.register("alpha", "other").status_code, 400)

    def test_login_required(self):
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 401)

    def test_non_admin_cannot_manage_users(self):
        self.register("Alpha", "alpha")
        self.login("alpha")
        self.add_user("doc")
        self.login("doc")
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 403)

    def test_facilities_are_isolated(self):
        self.register("Alpha", "alpha")
        beta_id = self.register("Beta", "beta").data["facility_id"]
        self.login("alpha")
        # A client-supplied facility must be ignored.
        self.assertEqual(self.add_user("doc", facility=beta_id).status_code, 201)
        self.login("beta")
        names = [u["username"] for u in self.client.get("/api/v1/users/").data["results"]]
        self.assertEqual(names, ["beta"])
        actions = [a["action"] for a in self.client.get("/api/v1/audit-logs/").data["results"]]
        self.assertEqual(actions, ["facility.registered"])

    def test_weak_password_rejected(self):
        self.register("Alpha", "alpha")
        self.login("alpha")
        response = self.client.post("/api/v1/users/", {
            "username": "doc", "password": "123", "role": "clinician"})
        self.assertEqual(response.status_code, 400)
