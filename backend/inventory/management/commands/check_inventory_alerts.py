from django.core.management.base import BaseCommand

from core.models import Facility
from core.notifications import notify
from inventory import alerts


class Command(BaseCommand):
    help = "Notify officers about expiring batches. Run daily (cron / scheduler)."

    def handle(self, *args, **options):
        count = 0
        for facility in Facility.objects.all():
            for a in alerts.expiry_alerts(facility):
                notify(facility, alerts.ALERT_ROLES,
                       f"{a['status'].replace('_', ' ').capitalize()}: {a['medicine']} "
                       f"batch {a['batch_number']} ({a['expiry_date']}, {a['quantity']} units)")
                count += 1
        self.stdout.write(f"{count} expiry notifications sent")
