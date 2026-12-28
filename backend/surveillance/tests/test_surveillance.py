from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from core.models import Facility, User
from surveillance.models import AlertThreshold, Disease

TODAY = timezone.localdate()


class SurveillanceTests(APITestCase):
    def user(self, facility, username, role):
        return User.objects.create_user(username=username, facility=facility, role=role)

    def setUp(self):
        self.authority = Facility.objects.create(name="Health Authority", kind="regulator")
        self.officer = self.user(self.authority, "officer", "surveillance_officer")
        self.north_a = Facility.objects.create(name="North A", kind="hospital", area="North")
        self.north_b = Facility.objects.create(name="North B", kind="hospital", area="North")
        self.south = Facility.objects.create(name="South C", kind="hospital", area="South")
        self.doc_a = self.user(self.north_a, "doc_a", "clinician")
        self.doc_b = self.user(self.north_b, "doc_b", "clinician")
        self.doc_s = self.user(self.south, "doc_s", "clinician")
        self.pharm = self.user(self.north_a, "pharm", "inventory_officer")
        self.cholera = Disease.objects.create(name="Cholera", code="A00")
        AlertThreshold.objects.create(disease=self.cholera, threshold_cases=10, window_days=7)

    def report(self, user, cases=5, days_ago=0, disease=None):
        self.client.force_authenticate(user)
        return self.client.post("/api/v1/surveillance/reports/", {
            "disease": (disease or self.cholera).pk, "case_count": cases,
            "report_date": (TODAY - timedelta(days=days_ago)).isoformat()})

    def review(self, report_id, action, data=None):
        self.client.force_authenticate(self.officer)
        return self.client.post(f"/api/v1/surveillance/reports/{report_id}/{action}/", data or {})

    def test_submit_and_validation(self):
        ok = self.report(self.doc_a)
        self.assertEqual((ok.status_code, ok.data["status"], ok.data["area"]),
                         (201, "submitted", "North"))
        self.assertEqual(self.report(self.doc_a).status_code, 400)               # duplicate day
        self.assertEqual(self.report(self.doc_a, cases=-1, days_ago=1).status_code, 400)
        self.assertEqual(self.report(self.doc_a, days_ago=-3).status_code, 400)  # future
        old = Disease.objects.create(name="Old", code="X", is_active=False)
        self.assertEqual(self.report(self.doc_a, days_ago=2, disease=old).status_code, 400)

    def test_roles_and_scope(self):
        self.report(self.doc_a)
        self.report(self.doc_s)
        self.client.force_authenticate(self.pharm)
        self.assertEqual(self.client.get("/api/v1/surveillance/reports/").status_code, 403)
        self.client.force_authenticate(self.doc_b)
        self.assertEqual(self.client.get("/api/v1/surveillance/reports/").data["count"], 0)
        self.client.force_authenticate(self.officer)
        self.assertEqual(self.client.get("/api/v1/surveillance/reports/").data["count"], 2)
        self.assertEqual(self.report(self.officer).status_code, 403)             # authority can't report
        self.client.force_authenticate(self.doc_a)
        report_id = self.client.get("/api/v1/surveillance/reports/").data["results"][0]["id"]
        self.assertEqual(self.review(report_id, "accept").status_code, 200)
        self.client.force_authenticate(self.doc_a)
        self.assertEqual(self.client.post(
            f"/api/v1/surveillance/reports/{report_id}/accept/").status_code, 403)

    def test_return_correct_resubmit_with_history(self):
        report_id = self.report(self.doc_a).data["id"]
        self.assertEqual(self.review(report_id, "return").status_code, 400)       # note required
        self.review(report_id, "return", {"note": "Count looks wrong"})
        self.assertEqual(self.doc_a.notifications.count(), 1)
        self.client.force_authenticate(self.doc_a)
        fixed = self.client.patch(f"/api/v1/surveillance/reports/{report_id}/", {"case_count": 4})
        self.assertEqual(fixed.data["status"], "submitted")
        self.assertEqual([e["event"] for e in fixed.data["events"]],
                         ["submitted", "returned", "corrected"])

    def test_accepted_report_is_locked(self):
        report_id = self.report(self.doc_a).data["id"]
        self.review(report_id, "accept")
        self.client.force_authenticate(self.doc_a)
        url = f"/api/v1/surveillance/reports/{report_id}/"
        self.assertEqual(self.client.patch(url, {"case_count": 1}).status_code, 400)
        self.assertEqual(self.client.delete(url).status_code, 400)

    def test_threshold_creates_one_alert_per_area_and_notifies_authority(self):
        a = self.report(self.doc_a, cases=6).data["id"]
        b = self.report(self.doc_b, cases=3).data["id"]
        self.review(a, "accept")
        self.review(b, "accept")
        self.assertEqual(self.client.get("/api/v1/surveillance/alerts/").data["count"], 0)  # 9 < 10
        c = self.report(self.doc_a, cases=4, days_ago=1).data["id"]
        self.review(c, "accept")                                                  # 13 >= 10
        alerts = self.client.get("/api/v1/surveillance/alerts/").data
        self.assertEqual(alerts["count"], 1)
        alert = alerts["results"][0]
        self.assertEqual((alert["area"], alert["observed_cases"]), ("North", 13))
        self.assertIn("human assessment", alert["notice"])
        self.assertEqual(self.officer.notifications.count(), 1)
        self.assertIn("Not a confirmed outbreak", self.officer.notifications.get().message)
        d = self.report(self.doc_b, cases=2, days_ago=1).data["id"]
        self.review(d, "accept")                                                  # no duplicate
        self.assertEqual(self.client.get("/api/v1/surveillance/alerts/").data["count"], 1)

    def test_pending_and_other_area_reports_do_not_trigger(self):
        self.report(self.doc_a, cases=50)                                         # not accepted
        south = self.report(self.doc_s, cases=9).data["id"]
        self.review(south, "accept")
        self.client.force_authenticate(self.officer)
        self.assertEqual(self.client.get("/api/v1/surveillance/alerts/").data["count"], 0)

    def test_investigation_flow(self):
        self.review(self.report(self.doc_a, cases=12).data["id"], "accept")
        alert = self.client.get("/api/v1/surveillance/alerts/").data["results"][0]
        url = f"/api/v1/surveillance/alerts/{alert['id']}/investigate/"
        self.client.post(url, {"findings": "Visited clinic", "outcome": "monitoring"})
        self.assertEqual(self.client.get(
            f"/api/v1/surveillance/alerts/{alert['id']}/").data["status"], "under_investigation")
        self.client.post(url, {"findings": "Resolved", "outcome": "false_signal"})
        self.assertEqual(self.client.get(
            f"/api/v1/surveillance/alerts/{alert['id']}/").data["status"], "closed")
        self.assertEqual(self.client.post(url, {"findings": "x", "outcome": "monitoring"}).status_code, 400)

    def test_facilities_cannot_see_alerts_or_set_thresholds(self):
        self.client.force_authenticate(self.doc_a)
        self.assertEqual(self.client.get("/api/v1/surveillance/alerts/").status_code, 403)
        self.assertEqual(self.client.post("/api/v1/surveillance/thresholds/", {
            "disease": self.cholera.pk, "threshold_cases": 1}).status_code, 403)

    def test_summary_counts_accepted_only_and_scopes_by_role(self):
        self.review(self.report(self.doc_a, cases=6).data["id"], "accept")
        self.review(self.report(self.doc_s, cases=3).data["id"], "accept")
        self.report(self.doc_b, cases=100)                                        # pending
        self.client.force_authenticate(self.officer)
        data = self.client.get("/api/v1/surveillance/summary/").data
        self.assertEqual(data["results"], [{"group": "Cholera", "cases": 9, "reports": 2}])
        self.assertEqual(data["pending_reports"], 1)
        by_area = self.client.get("/api/v1/surveillance/summary/?group_by=area").data["results"]
        self.assertEqual({r["group"]: r["cases"] for r in by_area}, {"North": 6, "South": 3})
        self.client.force_authenticate(self.doc_a)
        own = self.client.get("/api/v1/surveillance/summary/").data["results"]
        self.assertEqual(own[0]["cases"], 6)
        self.assertEqual(self.client.get("/api/v1/surveillance/summary/?group_by=x").status_code, 400)

    def test_summary_pdf(self):
        self.review(self.report(self.doc_a).data["id"], "accept")
        response = self.client.get("/api/v1/surveillance/summary/pdf/")
        self.assertTrue(response.content.startswith(b"%PDF"))
