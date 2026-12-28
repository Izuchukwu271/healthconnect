from datetime import date

from rest_framework.test import APITestCase

from core.models import Facility, User
from inventory.models import Batch, Medicine

NOTICE = {
    "reference_number": "REC-2026-001", "source": "National Medicines Agency",
    "reason": "Contamination found", "issued_date": "2026-12-01",
    "items": [{"medicine_name": "Paracetamol", "form": "tablet",
               "strength": "500 mg", "batch_number": "PCM-001"}],
}


class RecallTests(APITestCase):
    def make(self, name, kind, username, role, stock=None):
        facility = Facility.objects.create(name=name, kind=kind)
        user = User.objects.create_user(username=username, facility=facility, role=role)
        if stock is not None:
            medicine = Medicine.objects.create(
                facility=facility, name="paracetamol", form="Tablet", strength="500 MG")
            Batch.objects.create(medicine=medicine, batch_number="pcm-001",
                                 expiry_date=date(2028, 1, 1), quantity=stock)
        return user

    def setUp(self):
        self.agency = self.make("Agency", "regulator", "agency", "safety_officer")
        self.alpha = self.make("Alpha", "pharmacy", "alpha", "safety_officer", stock=50)
        self.alpha_inv = User.objects.create_user(
            username="alpha_inv", facility=self.alpha.facility, role="inventory_officer")
        self.beta = self.make("Beta", "pharmacy", "beta", "safety_officer", stock=20)
        self.gamma = self.make("Gamma", "pharmacy", "gamma", "safety_officer")  # no stock
        self.client.force_authenticate(self.agency)
        self.notice = self.client.post("/api/v1/safety/recalls/", NOTICE, format="json").data

    def activate(self):
        return self.client.post(f"/api/v1/safety/recalls/{self.notice['id']}/activate/")

    def action_of(self, user):
        self.client.force_authenticate(user)
        return self.client.get("/api/v1/safety/actions/").data["results"][0]

    def test_notice_starts_as_draft_with_no_facility_actions(self):
        self.assertEqual(self.notice["status"], "draft")
        self.client.force_authenticate(self.alpha)
        self.assertEqual(self.client.get("/api/v1/safety/actions/").data["count"], 0)

    def test_only_authorized_source_can_create(self):
        self.client.force_authenticate(self.alpha)
        response = self.client.post("/api/v1/safety/recalls/", {**NOTICE, "reference_number": "X"},
                                    format="json")
        self.assertEqual(response.status_code, 403)

    def test_cannot_register_as_regulator(self):
        self.client.force_authenticate(None)
        response = self.client.post("/api/v1/facilities/register/", {
            "facility_name": "Fake Agency", "kind": "regulator",
            "username": "fake", "password": "Str0ng-Pass-2026"})
        self.assertEqual(response.status_code, 400)

    def test_activation_finds_only_facilities_with_the_batch_and_notifies(self):
        response = self.activate()
        self.assertEqual(response.data["facilities_notified"], 2)
        self.assertEqual(response.data["status"], "active")
        self.assertEqual(self.action_of(self.alpha)["affected_quantity"], 50)
        self.client.force_authenticate(self.gamma)
        self.assertEqual(self.client.get("/api/v1/safety/actions/").data["count"], 0)
        self.assertEqual(self.alpha.notifications.count(), 1)
        self.assertEqual(self.alpha_inv.notifications.count(), 1)
        self.assertEqual(self.gamma.notifications.count(), 0)
        self.client.force_authenticate(self.agency)
        self.assertEqual(self.activate().status_code, 400)  # not twice

    def test_full_workflow_history_and_issuer_notified(self):
        self.activate()
        action = self.action_of(self.alpha)
        url = f"/api/v1/safety/actions/{action['id']}"
        self.assertEqual(self.client.post(f"{url}/record/", {
            "quarantined_quantity": 10, "disposed_quantity": 0}).status_code, 400)
        self.assertEqual(self.client.post(f"{url}/acknowledge/").status_code, 200)
        self.assertEqual(self.client.post(f"{url}/record/", {
            "quarantined_quantity": 50, "disposed_quantity": 20}).data["quarantined_quantity"], 50)
        done = self.client.post(f"{url}/complete/")
        self.assertEqual(done.data["status"], "completed")
        self.assertEqual([e["event"] for e in done.data["events"]],
                         ["notified", "acknowledged", "quantities_recorded", "completed"])
        self.assertEqual(self.agency.notifications.count(), 2)

    def test_quantity_rules(self):
        self.activate()
        action = self.action_of(self.alpha)
        url = f"/api/v1/safety/actions/{action['id']}"
        self.client.post(f"{url}/acknowledge/")
        for q, d in ((51, 0), (10, 11)):
            response = self.client.post(f"{url}/record/",
                                        {"quarantined_quantity": q, "disposed_quantity": d})
            self.assertEqual(response.status_code, 400)

    def test_notice_closes_when_all_facilities_complete(self):
        self.activate()
        for user in (self.alpha, self.beta):
            action = self.action_of(user)
            url = f"/api/v1/safety/actions/{action['id']}"
            self.client.post(f"{url}/acknowledge/")
            self.client.post(f"{url}/complete/")
        self.client.force_authenticate(self.agency)
        self.assertEqual(self.client.get("/api/v1/safety/recalls/").data["results"][0]["status"],
                         "closed")

    def test_facility_cannot_act_on_another_facilitys_action(self):
        self.activate()
        action = self.action_of(self.alpha)
        self.client.force_authenticate(self.beta)
        response = self.client.post(f"/api/v1/safety/actions/{action['id']}/acknowledge/")
        self.assertEqual(response.status_code, 404)

    def test_issuer_can_monitor_but_not_act(self):
        self.activate()
        self.client.force_authenticate(self.agency)
        self.assertEqual(self.client.get("/api/v1/safety/actions/").data["count"], 2)
        action_id = self.client.get("/api/v1/safety/actions/").data["results"][0]["id"]
        response = self.client.post(f"/api/v1/safety/actions/{action_id}/acknowledge/")
        self.assertEqual(response.status_code, 400)
