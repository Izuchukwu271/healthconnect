"""Demo data: two hospitals, two pharmacies, a regulator, every role, sample records.

For demonstrations only. Every account shares one well-known password, so never
run this against a production database.
"""
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from billing.models import LabTest
from core.models import Facility, User
from inventory.models import Batch, Medicine
from inventory.services import move_stock
from patients.models import Patient
from surveillance.models import AlertThreshold, Disease

PASSWORD = "Demo-Pass-2026!"
ROLES = ["admin", "facility_manager", "inventory_officer", "safety_officer",
         "surveillance_officer", "clinician", "lab_personnel", "auditor"]


class Command(BaseCommand):
    help = "Create demo facilities, users for every role, and sample data."

    def handle(self, *args, **options):
        if Facility.objects.filter(name="Regional Health Authority").exists():
            raise CommandError("Demo data already exists.")
        today = timezone.localdate()

        authority = Facility.objects.create(name="Regional Health Authority", kind="regulator")
        for role in ("safety_officer", "surveillance_officer", "admin"):
            User.objects.create_user(f"authority_{role}", f"{role}@demo.test", PASSWORD,
                                     facility=authority, role=role)

        sites = [("Douala General Hospital", "hospital", "dgh", "Littoral"),
                 ("Yaounde Central Hospital", "hospital", "ych", "Centre"),
                 ("Douala Community Pharmacy", "pharmacy", "dcp", "Littoral"),
                 ("Yaounde Health Pharmacy", "pharmacy", "yhp", "Centre")]
        for name, kind, code, area in sites:
            facility = Facility.objects.create(name=name, kind=kind, area=area)
            for role in ROLES:
                User.objects.create_user(f"{code}_{role}", f"{code}_{role}@demo.test", PASSWORD,
                                         facility=facility, role=role)
            if kind == "pharmacy":
                officer = User.objects.get(username=f"{code}_inventory_officer")
                medicine = Medicine.objects.create(facility=facility, name="Paracetamol",
                                                   form="tablet", strength="500 mg", minimum_stock=50)
                other = Medicine.objects.create(facility=facility, name="Amoxicillin",
                                                form="capsule", strength="250 mg", minimum_stock=20)
                for med, number, days, qty in [(medicine, "PCM-001", 400, 300), (medicine, "PCM-002", 20, 80),
                                               (other, "AMX-101", 200, 120)]:
                    batch = Batch.objects.create(medicine=med, batch_number=number,
                                                 expiry_date=today + timedelta(days=days))
                    move_stock(batch, "receipt", qty, officer)
            else:
                LabTest.objects.bulk_create([
                    LabTest(facility=facility, name="Malaria RDT", price_xaf=2500),
                    LabTest(facility=facility, name="Full Blood Count", price_xaf=6000),
                    LabTest(facility=facility, name="Blood Glucose", price_xaf=1500)])
                Patient.objects.create(facility=facility, full_name="Marie Ngono",
                                       date_of_birth="1988-03-14", sex="female", phone="670000111")
        for name, code in [("Cholera", "A00"), ("Malaria", "B54"), ("Measles", "B05")]:
            disease = Disease.objects.create(name=name, code=code)
            AlertThreshold.objects.create(disease=disease, threshold_cases=15, window_days=7)
        self.stdout.write(self.style.SUCCESS(
            f"Demo data created. Password for every account: {PASSWORD}\n"
            "Usernames: <code>_<role>, e.g. dgh_clinician, dcp_inventory_officer, "
            "authority_safety_officer (codes: dgh, ych, dcp, yhp)."))
