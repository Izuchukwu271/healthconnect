from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from core.models import Facility, User
from inventory.models import Batch, Medicine


class AvailabilityTests(APITestCase):
    def make_facility(self, name, quantity, days=200, share=True):
        facility = Facility.objects.create(name=name, kind="pharmacy", share_availability=share)
        medicine = Medicine.objects.create(
            facility=facility, name="Amoxicillin", form="capsule", strength="250 mg")
        Batch.objects.create(medicine=medicine, batch_number="X", quantity=quantity,
                             expiry_date=timezone.localdate() + timedelta(days=days))
        return facility

    def setUp(self):
        self.mine = self.make_facility("Mine", 5)
        self.open = self.make_facility("Open", 40)
        self.closed = self.make_facility("Closed", 90, share=False)
        self.expired = self.make_facility("Expired", 70, days=-3)
        user = User.objects.create_user(username="u", facility=self.mine, role="clinician")
        self.client.force_authenticate(user)

    def get(self, term="amox"):
        return self.client.get("/api/v1/inventory/availability/", {"search": term})

    def test_shows_only_sharing_other_facilities_with_unexpired_stock(self):
        rows = self.get().data["results"]
        self.assertEqual([(r["facility"], r["available"]) for r in rows], [("Open", 40)])

    def test_no_internal_details_exposed(self):
        self.assertEqual(set(self.get().data["results"][0]),
                         {"facility", "facility_kind", "medicine", "form", "strength", "available"})

    def test_short_search_rejected(self):
        self.assertEqual(self.get("am").status_code, 400)
        self.assertEqual(self.client.get("/api/v1/inventory/availability/").status_code, 400)

    def test_requires_login(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.get().status_code, 401)
