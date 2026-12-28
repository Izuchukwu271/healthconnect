from rest_framework.test import APITestCase

from billing.models import LabTest
from core.models import AuditLog, Facility, User


class PatientLabTests(APITestCase):
    def user(self, facility, username, role):
        return User.objects.create_user(username=username, facility=facility, role=role)

    def setUp(self):
        self.alpha = Facility.objects.create(name="Alpha Hospital", kind="hospital")
        self.beta = Facility.objects.create(name="Beta Hospital", kind="hospital")
        self.doc = self.user(self.alpha, "doc", "clinician")
        self.lab = self.user(self.alpha, "lab", "lab_personnel")
        self.lab2 = self.user(self.alpha, "lab2", "lab_personnel")
        self.manager = self.user(self.alpha, "mgr", "facility_manager")
        self.admin = self.user(self.alpha, "adm", "admin")
        self.pharm = self.user(self.alpha, "ph", "inventory_officer")
        self.outsider = self.user(self.beta, "out", "clinician")
        LabTest.objects.create(facility=self.alpha, name="Malaria RDT", price_xaf=5000)
        self.client.force_authenticate(self.doc)
        self.patient = self.client.post("/api/v1/patients/patients/", {
            "full_name": "Jane Doe", "date_of_birth": "1990-05-01",
            "sex": "female", "phone": "670000000"}).data

    def request_test(self):
        self.client.force_authenticate(self.doc)
        return self.client.post("/api/v1/patients/requests/", {
            "patient": self.patient["id"], "test_name": "Malaria RDT",
            "priority": "urgent"}).data

    def act(self, user, req, action, data=None):
        self.client.force_authenticate(user)
        return self.client.post(f"/api/v1/patients/requests/{req['id']}/{action}/", data or {})

    def full_flow(self):
        req = self.request_test()
        self.act(self.lab, req, "specimen", {"accepted": True, "specimen_type": "blood"})
        self.act(self.lab, req, "result", {"value": "Positive", "unit": ""})
        return req

    def test_patient_has_unique_id_and_validation(self):
        self.assertTrue(self.patient["patient_number"].startswith("P"))
        again = self.client.post("/api/v1/patients/patients/", {
            "full_name": "jane doe", "date_of_birth": "1990-05-01", "sex": "female"})
        self.assertEqual(again.status_code, 400)
        future = self.client.post("/api/v1/patients/patients/", {
            "full_name": "X", "date_of_birth": "2999-01-01", "sex": "male"})
        self.assertEqual(future.status_code, 400)

    def test_only_clinical_and_lab_roles_can_read_patients(self):
        for user in (self.manager, self.admin, self.pharm):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.get("/api/v1/patients/patients/").status_code, 403)
        self.client.force_authenticate(self.lab)
        self.assertEqual(self.client.get("/api/v1/patients/patients/").status_code, 200)
        self.assertEqual(self.client.post("/api/v1/patients/patients/", {
            "full_name": "Z", "date_of_birth": "2000-01-01", "sex": "male"}).status_code, 403)

    def test_phone_hidden_from_lab_staff(self):
        self.client.force_authenticate(self.lab)
        row = self.client.get("/api/v1/patients/patients/").data["results"][0]
        self.assertNotIn("phone", row)
        self.client.force_authenticate(self.doc)
        self.assertIn("phone", self.client.get("/api/v1/patients/patients/").data["results"][0])

    def test_other_facility_sees_nothing(self):
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get("/api/v1/patients/patients/").data["count"], 0)
        self.assertEqual(self.client.get(
            f"/api/v1/patients/patients/{self.patient['id']}/").status_code, 404)
        response = self.client.post("/api/v1/patients/requests/", {
            "patient": self.patient["id"], "test_name": "T"})
        self.assertEqual(response.status_code, 400)

    def test_viewing_a_patient_is_logged_without_the_name(self):
        self.client.get(f"/api/v1/patients/patients/{self.patient['id']}/")
        log = AuditLog.objects.get(action="patient.viewed")
        self.assertEqual(log.target, self.patient["patient_number"])

    def test_request_notifies_lab_without_patient_details(self):
        self.request_test()
        note = self.lab.notifications.get().message
        self.assertNotIn("Jane", note)
        self.assertNotIn("Malaria", note)
        self.assertEqual(self.pharm.notifications.count(), 0)

    def test_full_workflow_to_validated_result_and_notification(self):
        req = self.full_flow()
        done = self.act(self.lab2, req, "validate")
        self.assertEqual(done.data["status"], "validated")
        self.assertEqual(done.data["result"]["validated_by"], "lab2")
        note = self.doc.notifications.get().message
        self.assertNotIn("Positive", note)
        self.assertNotIn("Jane", note)

    def test_workflow_order_is_enforced(self):
        req = self.request_test()
        self.assertEqual(self.act(self.lab, req, "result", {"value": "x"}).status_code, 400)
        self.assertEqual(self.act(self.lab, req, "validate").status_code, 400)

    def test_rejected_specimen_can_be_replaced(self):
        req = self.request_test()
        bad = self.act(self.lab, req, "specimen", {"accepted": False, "specimen_type": "blood"})
        self.assertEqual(bad.status_code, 400)  # reason required
        self.act(self.lab, req, "specimen",
                 {"accepted": False, "specimen_type": "blood", "rejection_reason": "Clotted"})
        self.assertEqual(self.doc.notifications.count(), 1)
        ok = self.act(self.lab, req, "specimen", {"accepted": True, "specimen_type": "blood"})
        self.assertEqual(ok.data["status"], "specimen_received")

    def test_doctor_cannot_record_results_and_lab_cannot_request(self):
        req = self.request_test()
        self.assertEqual(self.act(self.doc, req, "result", {"value": "x"}).status_code, 403)
        self.client.force_authenticate(self.lab)
        response = self.client.post("/api/v1/patients/requests/", {
            "patient": self.patient["id"], "test_name": "T"})
        self.assertEqual(response.status_code, 403)

    def test_validated_result_is_locked(self):
        req = self.full_flow()
        self.act(self.lab, req, "validate")
        self.assertEqual(self.act(self.lab, req, "result", {"value": "Negative"}).status_code, 400)

    def test_pdf_report_only_after_validation(self):
        req = self.full_flow()
        self.client.force_authenticate(self.doc)
        url = f"/api/v1/patients/requests/{req['id']}/report/"
        self.assertEqual(self.client.get(url).status_code, 400)
        self.act(self.lab, req, "validate")
        self.client.force_authenticate(self.doc)
        response = self.client.get(url)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertTrue(AuditLog.objects.filter(action="lab.report_viewed").exists())

    def test_cancel_and_patient_delete_rules(self):
        req = self.request_test()
        url = f"/api/v1/patients/patients/{self.patient['id']}/"
        self.client.force_authenticate(self.doc)
        self.assertEqual(self.client.delete(url).status_code, 400)  # has requests
        self.assertEqual(self.act(self.doc, req, "cancel").data["status"], "cancelled")
        self.assertEqual(self.client.delete(url).status_code, 400)  # history is kept

    def test_summary_gives_counts_to_manager_but_no_details(self):
        self.request_test()
        self.client.force_authenticate(self.manager)
        data = self.client.get("/api/v1/patients/summary/").data
        self.assertEqual(data["patients"], 1)
        self.assertEqual(data["requests_by_status"], {"requested": 1})
