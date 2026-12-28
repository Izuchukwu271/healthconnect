from rest_framework.test import APITestCase

from core.models import Facility, User
from core.notifications import notify


class NotificationTests(APITestCase):
    def make_user(self, facility_name, username, role):
        facility, _ = Facility.objects.get_or_create(name=facility_name, kind="hospital")
        return User.objects.create_user(username=username, facility=facility, role=role)

    def setUp(self):
        self.officer = self.make_user("Alpha", "officer", "inventory_officer")
        self.clinician = self.make_user("Alpha", "clinician", "clinician")
        self.outsider = self.make_user("Beta", "outsider", "inventory_officer")
        notify(self.officer.facility, ["inventory_officer"], "Low stock")

    def test_only_matching_role_in_same_facility_is_notified(self):
        self.assertEqual(self.officer.notifications.count(), 1)
        self.assertEqual(self.clinician.notifications.count(), 0)
        self.assertEqual(self.outsider.notifications.count(), 0)

    def test_owner_can_list_and_mark_read(self):
        self.client.force_authenticate(self.officer)
        item = self.client.get("/api/v1/notifications/").data["results"][0]
        response = self.client.post(f"/api/v1/notifications/{item['id']}/read/")
        self.assertTrue(response.data["is_read"])

    def test_other_users_cannot_read_it(self):
        self.client.force_authenticate(self.outsider)
        pk = self.officer.notifications.get().pk
        self.assertEqual(self.client.post(f"/api/v1/notifications/{pk}/read/").status_code, 404)
