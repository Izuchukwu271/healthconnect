"""Report workflow and threshold evaluation. Alerts are signals for human review (FR-SUR-08)."""
from datetime import timedelta

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from core.models import AuditLog, Facility
from core.notifications import notify

from .models import (AlertThreshold, DiseaseReport, Investigation, ReportEvent,
                     SurveillanceAlert)

R = DiseaseReport.Status
REPORTER_ROLES = ["clinician", "facility_manager", "surveillance_officer"]
DISCLAIMER = "Signal for human assessment. Not a confirmed outbreak or a diagnosis."


def audit(user, action, target):
    AuditLog.objects.create(facility=user.facility, actor=user, action=action, target=target)


def event(report, user, name, note=""):
    ReportEvent.objects.create(report=report, actor=user, event=name, note=note)
    audit(user, f"disease_report.{name}", f"DR-{report.pk}")


@transaction.atomic
def submit(user, disease, report_date, case_count):
    report = DiseaseReport.objects.create(
        facility=user.facility, disease=disease, report_date=report_date,
        case_count=case_count, area=user.facility.area or "Unspecified", submitted_by=user)
    event(report, user, "submitted")
    return report


@transaction.atomic
def correct(report, user, **changes):
    if report.status == R.ACCEPTED:
        raise ValidationError("An accepted report can no longer be changed.")
    name = "corrected" if report.status == R.RETURNED else "edited"
    for field, value in changes.items():
        setattr(report, field, value)
    report.status, report.review_note = R.SUBMITTED, ""
    report.save()
    event(report, user, name)
    return report


@transaction.atomic
def accept(report, user):
    if report.status != R.SUBMITTED:
        raise ValidationError(f"Only a submitted report can be accepted (status: {report.status}).")
    report.status = R.ACCEPTED
    report.save(update_fields=["status", "updated_at"])
    event(report, user, "accepted")
    evaluate(report.disease, report.area)


@transaction.atomic
def return_report(report, user, note):
    if report.status != R.SUBMITTED:
        raise ValidationError(f"Only a submitted report can be returned (status: {report.status}).")
    if not note:
        raise ValidationError({"note": "Explain what must be corrected."})
    report.status, report.review_note = R.RETURNED, note
    report.save(update_fields=["status", "review_note", "updated_at"])
    event(report, user, "returned", note)
    notify(report.facility, REPORTER_ROLES, f"Report DR-{report.pk} needs correction")


def evaluate(disease, area):
    """Raise one open alert per disease and area when accepted cases reach the threshold."""
    rule = AlertThreshold.objects.filter(disease=disease).first()
    if not rule:
        return None
    start = timezone.localdate() - timedelta(days=rule.window_days - 1)
    total = DiseaseReport.objects.filter(
        disease=disease, area=area, status=R.ACCEPTED, report_date__gte=start,
        report_date__lte=timezone.localdate()).aggregate(t=Sum("case_count"))["t"] or 0
    if total < rule.threshold_cases:
        return None
    if SurveillanceAlert.objects.filter(disease=disease, area=area).exclude(
            status=SurveillanceAlert.Status.CLOSED).exists():
        return None
    alert = SurveillanceAlert.objects.create(
        disease=disease, area=area, observed_cases=total,
        threshold_cases=rule.threshold_cases, window_days=rule.window_days)
    for authority in Facility.objects.filter(kind=Facility.Kind.REGULATOR):
        notify(authority, ["surveillance_officer"],
               f"Signal for review: {disease.name} in {area} ({total} cases in "
               f"{rule.window_days} days). Not a confirmed outbreak.")
    return alert


@transaction.atomic
def investigate(alert, user, findings, outcome):
    if alert.status == SurveillanceAlert.Status.CLOSED:
        raise ValidationError("This alert is already closed.")
    record = Investigation.objects.create(
        alert=alert, investigator=user, findings=findings, outcome=outcome)
    alert.status = (SurveillanceAlert.Status.UNDER_INVESTIGATION
                    if outcome == Investigation.Outcome.MONITORING
                    else SurveillanceAlert.Status.CLOSED)
    alert.save(update_fields=["status"])
    audit(user, "alert.investigated", f"AL-{alert.pk}")
    return record
