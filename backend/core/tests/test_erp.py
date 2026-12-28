from unittest import mock

from django.core.cache import cache
from rest_framework.test import APITestCase

from core.models import AuditLog, Facility, SecurityEvent, User
from inventory.models import Batch, Medicine, StockTransaction
from inventory.services import move_stock
from safety.models import RecallAction, RecallItem, RecallNotice
from safety import services as safety_services

PASSWORD = "Str0ng-Pass-2026"


class ERPTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.alpha = Facility.objects.create(name="Alpha", kind="pharmacy")
        self.beta = Facility.objects.create(name="Beta", kind="pharmacy")
        self.admin = User.objects.create_user(
            username="admin_a", password=PASSWORD, facility=self.alpha, role="admin")
        self.clin = User.objects.create_user(
            username="clin_a", password=PASSWORD, facility=self.alpha, role="clinician")
        self.admin_b = User.objects.create_user(
            username="admin_b", password=PASSWORD, facility=self.beta, role="admin")

    def login(self, username, password=PASSWORD):
        return self.client.post("/api/v1/auth/login/", {"username": username, "password": password})

    # FR-ERP-05
    def test_login_success_and_failure_are_recorded_without_passwords(self):
        self.assertEqual(self.login("admin_a").status_code, 200)
        self.assertEqual(self.login("admin_a", "wrong-password-xyz").status_code, 401)
        self.assertEqual(self.login("nobody", "x").status_code, 401)
        events = list(SecurityEvent.objects.values_list("event", "username"))
        self.assertIn(("login_success", "admin_a"), events)
        self.assertIn(("login_failed", "admin_a"), events)
        self.assertIn(("login_failed", "nobody"), events)
        self.assertNotIn("wrong-password-xyz", str(list(SecurityEvent.objects.values())))

    def test_security_events_are_per_facility_and_admin_only(self):
        self.login("admin_b", "bad")
        self.login("admin_a")
        self.client.force_authenticate(self.admin)
        rows = self.client.get("/api/v1/security-events/").data["results"]
        self.assertEqual({r["username"] for r in rows}, {"admin_a"})
        self.client.force_authenticate(self.clin)
        self.assertEqual(self.client.get("/api/v1/security-events/").status_code, 403)

    # FR-ERP-07
    def test_health_for_admin_only(self):
        self.login("admin_a", "bad")
        self.client.force_authenticate(self.admin)
        data = self.client.get("/api/v1/health/").data
        self.assertEqual((data["status"], data["database"]), ("ok", "ok"))
        self.assertEqual(data["failed_logins_24h"], 1)
        self.assertEqual(data["active_users"], 2)
        self.client.force_authenticate(self.clin)
        self.assertEqual(self.client.get("/api/v1/health/").status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get("/api/v1/health/").status_code, 401)

    # FR-ERP-08
    def test_failed_stock_workflow_leaves_nothing_half_saved(self):
        medicine = Medicine.objects.create(facility=self.alpha, name="P", form="t", strength="1")
        batch = Batch.objects.create(medicine=medicine, batch_number="B", expiry_date="2030-01-01",
                                     quantity=10)
        with mock.patch("inventory.services.AuditLog.objects.create",
                        side_effect=RuntimeError("audit failed")):
            with self.assertRaises(RuntimeError):
                move_stock(batch, "issue", 4, self.admin)
        batch.refresh_from_db()
        self.assertEqual(batch.quantity, 10)
        self.assertEqual(StockTransaction.objects.count(), 0)

    def test_failed_recall_activation_leaves_nothing_half_saved(self):
        agency = Facility.objects.create(name="Agency", kind="regulator")
        officer = User.objects.create_user(username="ag", facility=agency, role="safety_officer")
        medicine = Medicine.objects.create(facility=self.alpha, name="P", form="t", strength="1")
        Batch.objects.create(medicine=medicine, batch_number="B", expiry_date="2030-01-01", quantity=5)
        notice = RecallNotice.objects.create(
            issuer=agency, reference_number="R1", source="Agency", reason="r",
            issued_date="2026-12-01", created_by=officer)
        RecallItem.objects.create(notice=notice, medicine_name="P", form="t", strength="1",
                                  batch_number="B")
        with mock.patch("safety.services.notify", side_effect=RuntimeError("notify failed")):
            with self.assertRaises(RuntimeError):
                safety_services.activate(notice, officer)
        notice.refresh_from_db()
        self.assertEqual(notice.status, "draft")
        self.assertEqual(RecallAction.objects.count(), 0)
        self.assertFalse(AuditLog.objects.filter(action="recall.activated").exists())


class AuditorAndPagingTests(APITestCase):
    def setUp(self):
        self.facility = Facility.objects.create(name="Alpha", kind="hospital")
        self.auditor = User.objects.create_user(username="aud", facility=self.facility, role="auditor")
        self.clin = User.objects.create_user(username="cl", facility=self.facility, role="clinician")

    def test_auditor_reads_audit_trail_but_not_users_or_health(self):
        self.client.force_authenticate(self.auditor)
        self.assertEqual(self.client.get("/api/v1/audit-logs/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/security-events/").status_code, 200)
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/health/").status_code, 403)

    def test_other_roles_cannot_read_audit_trail(self):
        self.client.force_authenticate(self.clin)
        self.assertEqual(self.client.get("/api/v1/audit-logs/").status_code, 403)

    def test_page_size_is_adjustable_but_capped(self):
        for i in range(25):
            AuditLog_create(self.facility, self.auditor, i)
        self.client.force_authenticate(self.auditor)
        self.assertEqual(len(self.client.get("/api/v1/audit-logs/").data["results"]), 20)
        self.assertEqual(len(self.client.get("/api/v1/audit-logs/?page_size=200").data["results"]), 25)


def AuditLog_create(facility, user, i):
    AuditLog.objects.create(facility=facility, actor=user, action="test", target=str(i))
