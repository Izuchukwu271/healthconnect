from rest_framework.test import APITestCase

from core.models import Facility, User
from inventory.models import Batch, Medicine


class StockTests(APITestCase):
    def make_user(self, facility_name, username):
        facility, _ = Facility.objects.get_or_create(name=facility_name, kind="pharmacy")
        return User.objects.create_user(
            username=username, facility=facility, role="inventory_officer")

    def setUp(self):
        self.officer = self.make_user("Alpha", "officer")
        self.outsider = self.make_user("Beta", "outsider")
        medicine = Medicine.objects.create(
            facility=self.officer.facility, name="Paracetamol",
            form="tablet", strength="500 mg")
        self.batch = Batch.objects.create(
            medicine=medicine, batch_number="B1", expiry_date="2027-06-30")
        self.client.force_authenticate(self.officer)

    def move(self, kind, quantity):
        return self.client.post("/api/v1/inventory/transactions/", {
            "batch": self.batch.pk, "kind": kind, "quantity": quantity})

    def balance(self):
        self.batch.refresh_from_db()
        return self.batch.quantity

    def test_receipt_then_issue_updates_balance_and_history(self):
        self.assertEqual(self.move("receipt", 100).status_code, 201)
        response = self.move("issue", 30)
        self.assertEqual(response.data["balance_after"], 70)
        self.assertEqual(response.data["performed_by"], "officer")
        self.assertEqual(self.balance(), 70)
        self.assertEqual(self.batch.transactions.count(), 2)

    def test_cannot_issue_more_than_available(self):
        self.move("receipt", 10)
        self.assertEqual(self.move("issue", 11).status_code, 400)
        self.assertEqual(self.balance(), 10)
        self.assertEqual(self.batch.transactions.count(), 1)

    def test_zero_and_negative_rejected(self):
        for quantity in (0, -5):
            self.assertEqual(self.move("receipt", quantity).status_code, 400)

    def test_other_facility_cannot_move_stock(self):
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.move("receipt", 5).status_code, 400)
        self.assertEqual(self.balance(), 0)

    def test_balance_cannot_be_edited_directly(self):
        self.client.patch(f"/api/v1/inventory/batches/{self.batch.pk}/", {"quantity": 999})
        self.assertEqual(self.balance(), 0)
