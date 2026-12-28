from rest_framework.test import APITestCase

from core.models import AuditLog, Facility, User

MEDICINE = {"name": "Paracetamol", "form": "tablet", "strength": "500 mg"}


class CatalogueTests(APITestCase):
    def make_user(self, facility_name, username, role):
        facility, _ = Facility.objects.get_or_create(name=facility_name, kind="pharmacy")
        return User.objects.create_user(username=username, facility=facility, role=role)

    def setUp(self):
        self.officer = self.make_user("Alpha", "officer", "inventory_officer")
        self.clinician = self.make_user("Alpha", "clinician", "clinician")
        self.outsider = self.make_user("Beta", "outsider", "inventory_officer")
        self.client.force_authenticate(self.officer)
        self.medicine = self.client.post("/api/v1/inventory/medicines/", MEDICINE).data

    def add_batch(self, number="B1"):
        return self.client.post("/api/v1/inventory/batches/", {
            "medicine": self.medicine["id"], "batch_number": number,
            "expiry_date": "2027-06-30"})

    def test_create_search_and_audit(self):
        response = self.client.get("/api/v1/inventory/medicines/?search=para")
        self.assertEqual(response.data["count"], 1)
        self.assertTrue(AuditLog.objects.filter(action="medicine.created").exists())

    def test_duplicates_rejected(self):
        again = self.client.post("/api/v1/inventory/medicines/", MEDICINE)
        self.assertEqual(again.status_code, 400)
        self.assertEqual(self.add_batch().status_code, 201)
        self.assertEqual(self.add_batch("b1").status_code, 400)

    def test_clinician_can_read_but_not_write(self):
        self.client.force_authenticate(self.clinician)
        self.assertEqual(self.client.get("/api/v1/inventory/medicines/").status_code, 200)
        self.assertEqual(self.add_batch().status_code, 403)

    def test_other_facility_cannot_see_or_use_medicine(self):
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get("/api/v1/inventory/medicines/").data["count"], 0)
        url = f"/api/v1/inventory/medicines/{self.medicine['id']}/"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.add_batch().status_code, 400)

    def test_medicine_with_batches_cannot_be_deleted(self):
        self.add_batch()
        url = f"/api/v1/inventory/medicines/{self.medicine['id']}/"
        self.assertEqual(self.client.delete(url).status_code, 400)
