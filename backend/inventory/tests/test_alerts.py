from datetime import timedelta

from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from core.models import Facility, User
from inventory.models import Batch, Medicine
from inventory.services import move_stock


class AlertTests(APITestCase):
    def setUp(self):
        self.facility = Facility.objects.create(name="Alpha", kind="pharmacy")
        self.officer = User.objects.create_user(
            username="officer", facility=self.facility, role="inventory_officer")
        self.clinician = User.objects.create_user(
            username="clin", facility=self.facility, role="clinician")
        self.medicine = Medicine.objects.create(
            facility=self.facility, name="Para", form="tablet",
            strength="500 mg", minimum_stock=20)
        today = timezone.localdate()
        self.soon = self.make_batch("SOON", today + timedelta(days=30), 50)
        self.old = self.make_batch("OLD", today - timedelta(days=1), 5)
        self.far = self.make_batch("FAR", today + timedelta(days=400), 100)
        self.empty = self.make_batch("EMPTY", today - timedelta(days=5), 0)
        self.client.force_authenticate(self.officer)

    def make_batch(self, number, expiry, quantity):
        return Batch.objects.create(medicine=self.medicine, batch_number=number,
                                    expiry_date=expiry, quantity=quantity)

    def test_expiry_statuses(self):
        rows = {r["batch_number"]: r["status"]
                for r in self.client.get("/api/v1/inventory/alerts/").data["expiry"]}
        self.assertEqual(rows, {"OLD": "expired", "SOON": "expiring_soon"})

    def test_warning_period_is_configurable(self):
        self.client.patch("/api/v1/inventory/settings/", {"expiry_warning_days": 500})
        rows = self.client.get("/api/v1/inventory/alerts/").data["expiry"]
        self.assertIn("FAR", [r["batch_number"] for r in rows])

    def test_clinician_cannot_change_settings(self):
        self.client.force_authenticate(self.clinician)
        response = self.client.patch("/api/v1/inventory/settings/", {"expiry_warning_days": 5})
        self.assertEqual(response.status_code, 403)

    def test_low_stock_detected_and_officer_notified_on_issue(self):
        self.assertEqual(self.client.get("/api/v1/inventory/alerts/").data["low_stock"], [])
        move_stock(self.far, "issue", 100, self.officer)  # total 55 -> still fine
        move_stock(self.soon, "issue", 40, self.officer)  # total 15 -> low
        low = self.client.get("/api/v1/inventory/alerts/").data["low_stock"]
        self.assertEqual(low[0]["total"], 15)
        self.assertEqual(self.officer.notifications.count(), 1)
        self.assertEqual(self.clinician.notifications.count(), 0)

    def test_command_notifies_for_expiry(self):
        call_command("check_inventory_alerts")
        self.assertEqual(self.officer.notifications.count(), 2)

    def test_alerts_are_per_facility(self):
        other = Facility.objects.create(name="Beta", kind="pharmacy")
        user = User.objects.create_user(username="o2", facility=other, role="inventory_officer")
        self.client.force_authenticate(user)
        data = self.client.get("/api/v1/inventory/alerts/").data
        self.assertEqual((data["expiry"], data["low_stock"]), ([], []))
