import json
from unittest import mock

from django.core import mail
from django.test import override_settings
from rest_framework.test import APITestCase

from billing.models import Bill, LabTest, Payment
from billing.providers import hmac_hex
from core.models import Facility, User


class BillingTests(APITestCase):
    def user(self, facility, username, role, email=""):
        return User.objects.create_user(username=username, facility=facility, role=role, email=email)

    def setUp(self):
        self.alpha = Facility.objects.create(name="Alpha", kind="hospital")
        self.beta = Facility.objects.create(name="Beta", kind="hospital")
        self.doc = self.user(self.alpha, "doc", "clinician")
        self.lab = self.user(self.alpha, "lab", "lab_personnel", "lab@example.com")
        self.mgr = self.user(self.alpha, "mgr", "facility_manager")
        self.pharm = self.user(self.alpha, "ph", "inventory_officer")
        self.outsider = self.user(self.beta, "out", "clinician")
        LabTest.objects.create(facility=self.alpha, name="Malaria RDT", price_xaf=5000)
        self.client.force_authenticate(self.doc)
        patient = self.client.post("/api/v1/patients/patients/", {
            "full_name": "Jane Doe", "date_of_birth": "1990-05-01", "sex": "female"}).data
        self.patient = patient

    def request_test(self, priority="routine", test="Malaria RDT"):
        self.client.force_authenticate(self.doc)
        return self.client.post("/api/v1/patients/requests/", {
            "patient": self.patient["id"], "test_name": test, "priority": priority})

    def bill_of(self, request_id):
        self.client.force_authenticate(self.doc)
        return [b for b in self.client.get("/api/v1/billing/bills/").data["results"]
                if b["request_number"] == f"LR-{request_id}"][0]

    def pay(self, bill, **data):
        self.client.force_authenticate(self.doc)
        return self.client.post(f"/api/v1/billing/bills/{bill['id']}/pay/", data)

    def test_bill_created_from_price_list(self):
        req = self.request_test()
        self.assertEqual(req.status_code, 201)
        bill = self.bill_of(req.data["id"])
        self.assertEqual((bill["amount"], bill["status"]), (5000, "unpaid"))
        self.assertNotIn("Jane", json.dumps(bill))

    def test_unknown_test_rejected(self):
        self.assertEqual(self.request_test(test="MRI").status_code, 400)

    def test_lab_blocked_until_paid_unless_urgent(self):
        req = self.request_test().data
        self.client.force_authenticate(self.lab)
        url = f"/api/v1/patients/requests/{req['id']}/specimen/"
        body = {"accepted": True, "specimen_type": "blood"}
        self.assertEqual(self.client.post(url, body).status_code, 400)
        urgent = self.request_test(priority="urgent").data
        self.client.force_authenticate(self.lab)
        self.assertEqual(self.client.post(
            f"/api/v1/patients/requests/{urgent['id']}/specimen/", body).status_code, 200)

    def test_mobile_money_flow_receipt_and_notification(self):
        bill = self.bill_of(self.request_test().data["id"])
        self.assertEqual(self.pay(bill, method="mobile_money", operator="mtn",
                                  phone="670000000").status_code, 201)
        payment = Payment.objects.get()
        self.assertEqual((payment.status, payment.payer_phone), ("pending", "+23767****000"))
        self.assertEqual(self.pay(bill, method="mobile_money", operator="mtn",
                                  phone="670000000").status_code, 400)  # one at a time
        self.client.force_authenticate(self.doc)
        done = self.client.post(f"/api/v1/billing/payments/{payment.pk}/simulate/",
                                {"outcome": "successful"})
        self.assertEqual(done.data["status"], "successful")
        self.assertEqual(Bill.objects.get().status, "paid")
        self.assertTrue(self.lab.notifications.filter(message__contains="was paid").exists())
        pdf = self.client.get(f"/api/v1/billing/payments/{payment.pk}/receipt/")
        self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.assertEqual(self.pay(bill, method="cash").status_code, 400)  # already paid

    def test_failed_payment_can_be_retried(self):
        bill = self.bill_of(self.request_test().data["id"])
        self.pay(bill, method="mobile_money", operator="orange", phone="690000000")
        payment = Payment.objects.get()
        self.client.post(f"/api/v1/billing/payments/{payment.pk}/simulate/", {"outcome": "failed"})
        payment.refresh_from_db()
        self.assertEqual(payment.status, "failed")
        self.assertIsNone(payment.receipt_number)
        self.assertEqual(self.client.get(
            f"/api/v1/billing/payments/{payment.pk}/receipt/").status_code, 400)
        self.assertEqual(self.pay(bill, method="cash").status_code, 201)

    def test_cash_payment_settles_immediately(self):
        bill = self.bill_of(self.request_test().data["id"])
        response = self.pay(bill, method="cash")
        self.assertEqual((response.data["status"], response.data["receipt_number"][:3]),
                         ("successful", "RC-"))

    def test_phone_validation(self):
        bill = self.bill_of(self.request_test().data["id"])
        self.assertEqual(self.pay(bill, method="mobile_money", operator="mtn",
                                  phone="12345").status_code, 400)

    def webhook(self, payload, signature=None):
        raw = json.dumps(payload).encode()
        self.client.force_authenticate(None)
        sig = hmac_hex(__import__("django.conf").conf.settings.SECRET_KEY, raw) \
            if signature is None else signature
        return self.client.post("/api/v1/billing/webhooks/notchpay/", raw,
                                content_type="application/json", HTTP_X_NOTCH_SIGNATURE=sig)

    def test_webhook_rejects_bad_signature_and_is_idempotent(self):
        bill = self.bill_of(self.request_test().data["id"])
        self.pay(bill, method="mobile_money", operator="mtn", phone="670000000")
        payment = Payment.objects.get()
        payment.mock_outcome = "successful"
        payment.save()
        payload = {"data": {"reference": payment.provider_reference}}
        self.assertEqual(self.webhook(payload, signature="forged").status_code, 400)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "pending")
        self.assertEqual(self.webhook(payload).status_code, 200)
        self.assertEqual(self.webhook(payload).status_code, 200)  # repeated callback
        self.assertEqual(Payment.objects.get().receipt_number, "RC-%06d" % payment.pk)
        self.assertEqual(self.lab.notifications.filter(message__contains="was paid").count(), 1)

    def test_amount_mismatch_is_not_settled(self):
        bill = self.bill_of(self.request_test().data["id"])
        self.pay(bill, method="mobile_money", operator="mtn", phone="670000000")
        payment = Payment.objects.get()
        with mock.patch("billing.providers.MockProvider.fetch_status",
                        return_value={"status": "complete", "amount": 1, "currency": "XAF"}):
            from billing import services
            services.reconcile(payment)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "pending")

    def test_provider_outage_marks_payment_failed_and_returns_502(self):
        from billing.providers import ProviderError
        bill = self.bill_of(self.request_test().data["id"])
        with mock.patch("billing.providers.MockProvider.initiate", side_effect=ProviderError("down")):
            self.assertEqual(self.pay(bill, method="mobile_money", operator="mtn",
                                      phone="670000000").status_code, 502)
        self.assertEqual(Payment.objects.get().status, "failed")

    def test_access_rules(self):
        bill = self.bill_of(self.request_test().data["id"])
        self.client.force_authenticate(self.pharm)
        self.assertEqual(self.client.get("/api/v1/billing/bills/").status_code, 403)
        self.client.force_authenticate(self.mgr)
        self.assertEqual(self.client.get("/api/v1/billing/bills/").status_code, 200)
        self.assertEqual(self.client.post(f"/api/v1/billing/bills/{bill['id']}/pay/",
                                          {"method": "cash"}).status_code, 403)
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get("/api/v1/billing/bills/").data["count"], 0)
        self.assertEqual(self.client.post(f"/api/v1/billing/bills/{bill['id']}/pay/",
                                          {"method": "cash"}).status_code, 404)

    def test_price_list_managed_by_lab_or_admin_only(self):
        self.client.force_authenticate(self.doc)
        self.assertEqual(self.client.post("/api/v1/billing/tests/", {"name": "X", "price_xaf": 1}).status_code, 403)
        self.client.force_authenticate(self.lab)
        self.assertEqual(self.client.post("/api/v1/billing/tests/", {"name": "X", "price_xaf": 1000}).status_code, 201)
        self.assertEqual(self.client.post("/api/v1/billing/tests/", {"name": "x", "price_xaf": 1000}).status_code, 400)

    def test_email_sent_without_sensitive_details(self):
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.request_test()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["lab@example.com"])
        text = mail.outbox[0].subject + mail.outbox[0].body
        self.assertNotIn("Jane", text)
        self.assertNotIn("Malaria", text)

    @override_settings(EMAIL_NOTIFICATIONS=False)
    def test_email_can_be_switched_off(self):
        mail.outbox.clear()
        with self.captureOnCommitCallbacks(execute=True):
            self.request_test()
        self.assertEqual(len(mail.outbox), 0)
