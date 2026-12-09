from django.core.management.base import BaseCommand, CommandError

from core.models import Facility, User


class Command(BaseCommand):
    help = "Create a regulator facility (authorized recall source) and its first officer."

    def add_arguments(self, parser):
        parser.add_argument("--name", required=True)
        parser.add_argument("--username", required=True)
        parser.add_argument("--password", required=True)

    def handle(self, *args, **o):
        if Facility.objects.filter(name=o["name"]).exists() or \
                User.objects.filter(username=o["username"]).exists():
            raise CommandError("That name or username already exists.")
        facility = Facility.objects.create(name=o["name"], kind=Facility.Kind.REGULATOR)
        User.objects.create_user(username=o["username"], password=o["password"],
                                 facility=facility, role=User.Role.SAFETY_OFFICER)
        self.stdout.write("Regulator created.")
